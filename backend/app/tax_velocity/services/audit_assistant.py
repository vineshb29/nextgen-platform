from __future__ import annotations

import base64
import io
import json
import math
import os
import re
from typing import Iterable, List, Sequence, Tuple
from urllib.parse import urlparse

import numpy as np
import pandas as pd
import pdfplumber

from app.core import llm_client
from app.core.config import settings
from openpyxl import load_workbook
from pydantic import BaseModel, Field, ValidationError, model_validator


class AuditAssistantError(RuntimeError):
    """Raised when the audit assistant pipeline fails."""


def _clean_text(raw: str) -> str:
    text = re.sub(r"[\x00-\x1F\x7F]+", " ", raw or "")
    text = re.sub(r"\s+", " ", text)
    return text.strip()


def _normalize_azure_endpoint(raw: str) -> str:
    raw = (raw or "").strip()
    if not raw:
        return raw
    parsed = urlparse(raw)
    if parsed.scheme and parsed.netloc:
        return f"{parsed.scheme}://{parsed.netloc}"
    return raw.rstrip("/")


def _load_pdf_text(name: str, data: bytes) -> str:
    try:
        with pdfplumber.open(io.BytesIO(data)) as pdf:
            pieces: List[str] = []
            for page in pdf.pages:
                x0, y0, x1, y1 = page.bbox
                crop = (x0 + 50, y0 + 50, x1 - 50, y1 - 50)
                txt = (page.within_bbox(crop).extract_text() or "").strip()
                if txt:
                    pieces.append(txt)
        combined = " ".join(pieces)
        return _clean_text(combined)
    except Exception as exc:  # noqa: BLE001
        raise AuditAssistantError(f"Failed to read PDF '{name}': {exc}") from exc


def _chunk_text_words(text: str, chunk_size: int, chunk_overlap: int) -> List[str]:
    words = text.split()
    if not words:
        return []
    stride = max(1, chunk_size - chunk_overlap)
    chunks: List[str] = []
    for start in range(0, len(words), stride):
        segment = words[start : start + chunk_size]
        if segment:
            chunks.append(" ".join(segment))
    return chunks


def _normalize_vectors(mat: np.ndarray) -> np.ndarray:
    if mat.size == 0:
        return mat
    norms = np.linalg.norm(mat, axis=1, keepdims=True)
    norms[norms == 0] = 1.0
    return mat / norms


def _cosine_top_k(embeddings: np.ndarray, query: np.ndarray, k: int) -> List[int]:
    if embeddings.size == 0:
        return []
    query_norm = query / (np.linalg.norm(query) or 1.0)
    scores = embeddings @ query_norm
    top_indices = np.argsort(scores)[::-1][:k]
    return [int(i) for i in top_indices if scores[i] > -1]


class _AzureClient:
    def __init__(self) -> None:
        endpoint = getattr(settings, "azure_openai_base_endpoint", None) or getattr(settings, "AZURE_OPENAI_ENDPOINT", None)
        api_key = getattr(settings, "AZURE_OPENAI_API_KEY", None)

        if not endpoint or not str(endpoint).startswith("https://"):
            raise AuditAssistantError("AZURE_OPENAI_ENDPOINT is missing or invalid.")
        if not api_key:
            raise AuditAssistantError("AZURE_OPENAI_API_KEY is missing.")

    def close(self) -> None:
        pass

    def embeddings(self, texts: Sequence[str]) -> np.ndarray:
        if not texts:
            return np.zeros((0, 1), dtype=np.float32)
        try:
            vectors = llm_client.embed_batch(list(texts))
            if not vectors:
                raise AuditAssistantError("Embedding service returned no vectors.")
            return _normalize_vectors(np.array(vectors, dtype=np.float32))
        except Exception as exc:
            raise AuditAssistantError(f"Embedding request failed: {exc}") from exc

    def chat(self, system: str, user: str) -> str:
        try:
            # Detect JSON intent from system content to use fast_json + json_mode
            is_json_mode = "json" in system.lower() or "schema" in system.lower() or "json_object" in system.lower()
            purpose = "fast_json" if is_json_mode else "answer"

            content = llm_client.chat_for_purpose(
                purpose=purpose,
                system=system,
                user=user,
                temperature=0.2,
                max_tokens=1200,
                json_mode=is_json_mode,
            )
            return (content or "").strip()
        except Exception as exc:
            raise AuditAssistantError(f"Chat completion failed: {exc}") from exc


class InherentRisk(BaseModel):
    risk_type: str
    fraud_risk_factor: str = Field(..., alias="Fraud_Risk_Factor", pattern="^(Yes|No)$")
    internal_controls: str
    likelihood: str = Field(..., pattern="^(High|Low)$")
    likelihood_explanation: str
    material_quantitative_impact: str = Field(..., alias="Material_Quantitative_Impact", pattern="^(High|Low)$")
    impact_explanation: str
    conclusion: str
    sr: str = Field(..., alias="SR", pattern="^(SR|No SR)$")

    @model_validator(mode="after")
    def _enforce_sr(self) -> "InherentRisk":
        if self.likelihood == "High" and self.material_quantitative_impact == "High":
            object.__setattr__(self, "sr", "SR")
        else:
            object.__setattr__(self, "sr", "No SR")
        return self

    class Config:
        populate_by_name = True


class WorkbookPayload(BaseModel):
    filename: str
    content_b64: str


class AuditAssistantResult(BaseModel):
    message: str
    workbooks: List[WorkbookPayload]
    warnings: List[str] = Field(default_factory=list)


def _coerce_high_low(value: str | None) -> str:
    if not value:
        return "Low"
    lowered = value.strip().lower()
    return "High" if "high" in lowered else "Low"


def _coerce_yes_no(value: str | None) -> str:
    if not value:
        return "No"
    lowered = value.strip().lower()
    return "Yes" if "yes" in lowered else "No"


def _parse_risks(raw: str) -> List[InherentRisk]:
    fence_pattern = re.compile(r"^```(?:json)?\s*(.*)\s*```$", re.DOTALL)
    match = fence_pattern.match(raw.strip())
    if match:
        raw = match.group(1)

    try:
        data = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise AuditAssistantError(f"Risk response was not valid JSON: {exc}") from exc

    if not isinstance(data, list):
        raise AuditAssistantError("Risk response must be a JSON array.")

    risks: List[InherentRisk] = []
    for index, item in enumerate(data):
        mapped = {
            "risk_type": item.get("risk_type") or "",
            "Fraud_Risk_Factor": _coerce_yes_no(item.get("Fraud Risk Factor?")),
            "internal_controls": item.get("Internal Controls", "Not provided"),
            "likelihood": _coerce_high_low(item.get("Likelihood")),
            "likelihood_explanation": item.get("Likelihood Explanation", "Not provided"),
            "Material_Quantitative_Impact": _coerce_high_low(item.get("Material Quantitative Impact?")),
            "impact_explanation": item.get("Impact Explanation", "Not provided"),
            "conclusion": item.get("Conclusion", "Not provided"),
            "SR": "No SR",
        }
        try:
            risks.append(InherentRisk(**mapped))
        except ValidationError as exc:
            raise AuditAssistantError(f"Risk item {index} failed validation: {exc}") from exc
    return risks


def _make_answer_prompt(context: str) -> str:
    return (
        "You are a world-class corporate analysis assistant for an expert audit team. "
        "Use the context below to answer due diligence questions. "
        "Use the internet to answer any questions you aren't aware of the answers to.\n\n"
        f"Context:\n{context}\n\n"
        "Respond in natural, flowing English paragraphs. Do not use any markdown syntax. "
        "Cite your sources in square brackets like [1], [2], etc. at the relevant point in the response. "
        "At the end, include a list of the sources used, each on a new line, prefixed with the corresponding number. "
        "Be very specific about the part of the website and the subpage used to take the info from. "
        "Don't just list the main page of the webpage.\n"
        "Example: [1] https://example.com/example_sub_directory"
    )


def _build_context_from_hits(hits: List[Tuple[str, str]]) -> str:
    if not hits:
        return "No relevant chunks retrieved."
    return "\n".join(f"[{name}] {snippet}" for name, snippet in hits)


def _build_structured_prompt(base_prompt: str, context: str, company_name: str, audit_year: str) -> str:
    schema_instruction = (
        "When you answer, return only a JSON array of objects, each matching exactly this schema:\n"
        '[\n  {\n    "risk_type": "string",\n    "Fraud Risk Factor?": "Yes"|"No",\n'
        '    "Internal Controls": "string",\n    "Likelihood": "High"|"Low",\n'
        '    "Likelihood Explanation": "string",\n    "Material Quantitative Impact?": "High"|"Low",\n'
        '    "Impact Explanation": "string",\n    "Conclusion": "string",\n    "SR?": "SR"|"No SR"\n  }\n]'
    )
    instructions = (
        "You are an expert audit assistant. "
        f"Use the provided context to identify sources of inherent risk within the enterprise {company_name} "
        f"in the year {audit_year}, and fill in each field per item of risk that you identify. "
        "Keep each field short, max 5-10 words.\n"
    )
    return instructions + schema_instruction + "\n\n" + context + "\n\n" + base_prompt


def _encode_workbook(name: str, stream: io.BytesIO) -> WorkbookPayload:
    stream.seek(0)
    encoded = base64.b64encode(stream.read()).decode("utf-8")
    return WorkbookPayload(filename=name, content_b64=encoded)


def run_audit_assistant_pipeline(
    *,
    public_docs: Iterable[Tuple[str, bytes]],
    client_docs: Iterable[Tuple[str, bytes]],
    variables_workbook: bytes,
    template_workbook: bytes,
    company_name: str,
    audit_year: str,
    chunk_size: int = 200,
    chunk_overlap: int = 50,
    top_k: int = 5,
) -> AuditAssistantResult:
    if chunk_size <= 0:
        raise AuditAssistantError("Chunk size must be positive.")
    if not (0 <= chunk_overlap < chunk_size):
        raise AuditAssistantError("Chunk overlap must be between 0 and chunk size - 1.")
    if top_k <= 0:
        raise AuditAssistantError("Top-k must be positive.")
    if not company_name.strip():
        raise AuditAssistantError("Company name is required.")
    if not audit_year.strip():
        raise AuditAssistantError("Audit year is required.")

    client = _AzureClient()
    try:
        pub_texts = {name: _load_pdf_text(name, data) for name, data in public_docs}
        cli_texts = {name: _load_pdf_text(name, data) for name, data in client_docs}

        pub_chunks: List[str] = []
        pub_meta: List[Tuple[str, int]] = []
        for name, text in pub_texts.items():
            segments = _chunk_text_words(text, chunk_size, chunk_overlap)
            pub_chunks.extend(segments)
            pub_meta.extend((name, idx) for idx in range(len(segments)))

        cli_chunks: List[str] = []
        cli_meta: List[Tuple[str, int]] = []
        for name, text in cli_texts.items():
            segments = _chunk_text_words(text, chunk_size, chunk_overlap)
            cli_chunks.extend(segments)
            cli_meta.extend((name, idx) for idx in range(len(segments)))

        pub_embeddings = client.embeddings(pub_chunks) if pub_chunks else np.zeros((0, 1), dtype=np.float32)
        cli_embeddings = client.embeddings(cli_chunks) if cli_chunks else np.zeros((0, 1), dtype=np.float32)

        df1300 = pd.read_excel(io.BytesIO(variables_workbook), sheet_name="1300")
        df_memo = pd.read_excel(io.BytesIO(template_workbook), sheet_name="Memo")

        if "Generated answer" not in df1300.columns:
            df1300["Generated answer"] = ""
        if "Sources" not in df1300.columns:
            df1300["Sources"] = ""

        total_rows = len(df1300)
        warnings: List[str] = []

        for index, row in df1300.iterrows():
            question = str(row.get("Question", "") or "").strip()
            example = str(row.get("Best practice answer", "") or "").strip()

            if not question:
                warnings.append(f"Row {index + 2}: missing question text.")
                continue

            number_cell = row.get("#")
            if isinstance(number_cell, float) and math.isnan(number_cell):
                continue

            query_vector: np.ndarray | None = None
            if pub_chunks or cli_chunks:
                query_vector = client.embeddings([question])[0]

            hits_pub: List[Tuple[str, str]] = []
            if pub_chunks and query_vector is not None:
                pub_hit_indices = _cosine_top_k(pub_embeddings, query_vector, top_k)
                hits_pub = [(pub_meta[i][0], pub_chunks[i]) for i in pub_hit_indices]

            hits_cli: List[Tuple[str, str]] = []
            if cli_chunks and query_vector is not None:
                cli_hit_indices = _cosine_top_k(cli_embeddings, query_vector, top_k)
                hits_cli = [(cli_meta[i][0], cli_chunks[i]) for i in cli_hit_indices]

            context = "PUBLIC CONTEXT:\n" + _build_context_from_hits(hits_pub)
            context += "\n\nCLIENT CONTEXT:\n" + _build_context_from_hits(hits_cli)
            context += f"\n\nFORMAT EXAMPLE:\n Q: {question}\n A: {example}"
            context += "\nDO NOT RESPOND WITH MARKDOWN"

            system_prompt = _make_answer_prompt(context)
            answer_text = client.chat(system_prompt, question)

            if "\n[1]" in answer_text:
                split = answer_text.find("\n[1]")
                main_answer = answer_text[:split].strip()
                sources = answer_text[split:].strip()
            else:
                main_answer = answer_text.strip()
                sources = ""

            df1300.at[index, "Generated answer"] = main_answer
            df1300.at[index, "Sources"] = sources

        df_memo = df_memo.copy()
        df_memo.iloc[2, 2] = company_name
        df_memo.iloc[4, 2] = audit_year

        risk_prompt = (
            f"Use the provided context to identify sources of inherent risk within the enterprise {company_name} "
            f"in the year {audit_year} and fill in each field per item of risk that you identify. "
            "Keep each field short, max 5-10 words.\n"
        )
        risk_context = "PUBLIC CONTEXT:\n" + "\n".join(f"[{name}]: {text}" for name, text in pub_texts.items())
        risk_context += "\n\nCLIENT CONTEXT:\n" + "\n".join(f"[{name}]: {text}" for name, text in cli_texts.items())
        structured_prompt = _build_structured_prompt(risk_prompt, risk_context, company_name, audit_year)
        raw_risks = client.chat(structured_prompt, "Return the JSON array now.")
        risks = _parse_risks(raw_risks)

        start_excel_row = 31
        start_idx = start_excel_row - 2
        cols = [
            "Fraud Risk Factor?",
            "Internal Controls",
            "Likelihood",
            "Likelihood Explanation",
            "Material Quantitative Impact?",
            "Impact Explanation",
            "Conclusion",
            "SR?",
        ]
        for column in cols:
            if column not in df_memo.columns:
                df_memo[column] = ""

        needed_rows = start_idx + len(risks)
        if len(df_memo) < needed_rows:
            extra = needed_rows - len(df_memo)
            df_memo = pd.concat(
                [df_memo, pd.DataFrame([[None] * len(df_memo.columns)] * extra, columns=df_memo.columns)],
                ignore_index=True,
            )

        for offset, risk in enumerate(risks):
            row_idx = start_idx + offset
            df_memo.iat[row_idx, 0] = offset + 1
            df_memo.iat[row_idx, 1] = risk.risk_type
            mapped_fields = {
                "Fraud Risk Factor?": risk.fraud_risk_factor,
                "Internal Controls": risk.internal_controls,
                "Likelihood": risk.likelihood,
                "Likelihood Explanation": risk.likelihood_explanation,
                "Material Quantitative Impact?": risk.material_quantitative_impact,
                "Impact Explanation": risk.impact_explanation,
                "Conclusion": risk.conclusion,
                "SR?": risk.sr,
            }
            for column_name, value in mapped_fields.items():
                col_idx = df_memo.columns.get_loc(column_name)
                df_memo.iat[row_idx, col_idx] = value

        wb_1300 = load_workbook(io.BytesIO(variables_workbook))
        ws1300 = wb_1300["1300"]
        for row in ws1300.iter_rows(min_row=2, max_row=ws1300.max_row, max_col=len(df1300.columns)):
            for cell in row:
                try:
                    cell.value = None
                except AttributeError:
                    pass
        for r_index, values in enumerate(df1300.itertuples(index=False, name=None), start=2):
            for c_index, value in enumerate(values, start=1):
                if isinstance(value, float) and math.isnan(value):
                    cell_value = None
                else:
                    cell_value = value
                ws1300.cell(row=r_index, column=c_index, value=cell_value)
        buffer1300 = io.BytesIO()
        wb_1300.save(buffer1300)

        wb_memo = load_workbook(io.BytesIO(template_workbook))
        ws_memo = wb_memo["Memo"]
        for row in ws_memo.iter_rows(min_row=2, max_row=ws_memo.max_row, max_col=len(df_memo.columns)):
            for cell in row:
                try:
                    cell.value = None
                except AttributeError:
                    pass
        for r_index, values in enumerate(df_memo.itertuples(index=False, name=None), start=2):
            for c_index, value in enumerate(values, start=1):
                if isinstance(value, float) and math.isnan(value):
                    cell_value = None
                else:
                    cell_value = value
                ws_memo.cell(row=r_index, column=c_index, value=cell_value)
        buffer_memo = io.BytesIO()
        wb_memo.save(buffer_memo)

        workbooks = [
            _encode_workbook("1300_only.xlsx", buffer1300),
            _encode_workbook("Memo_only.xlsx", buffer_memo),
        ]

        message = f"Processed {total_rows} questions and generated {len(risks)} inherent risks."
        return AuditAssistantResult(message=message, workbooks=workbooks, warnings=warnings)
    finally:
        client.close()



