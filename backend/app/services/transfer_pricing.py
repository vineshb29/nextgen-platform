from __future__ import annotations

import logging
import re
import tempfile
from difflib import SequenceMatcher
from typing import Dict, IO, List, Tuple

import openpyxl
import pandas as pd
import pdfplumber
from docx import Document
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from pptx import Presentation
from pptx.enum.shapes import MSO_SHAPE_TYPE

from app.core.llm_client import chat

logger = logging.getLogger(__name__)


class TransferPricingValidationError(ValueError):
    """Raised when a generated transfer-pricing file is not safe to return."""

SYSTEM_PROMPT = (
    "You are an expert on Transfer Pricing and financial analysis. "
    "Use the information in the following context to answer the user's question. "
    "Assign the greatest priority to the information that you gather from the financial analysis and the interview transcript. "
    "If asked something not covered in this data, you may search the web. "
    "Ensure your analysis is CONCISE, SHARP, in paragraph form, and not long. Never use bullet points. "
    "DO NOT INCLUDE MARKDOWN FORMATTING OR # SIGNS. Keep it to 200-300 words, maintain a professional tone. "
    "Make sure to include direct sources and citations for the data you use for your decisions. Also include your reasoning for conclusions in brackets (). "
    "If something is from the transcript or financial statement, include that citation in brackets with a URL to the specific section. "
    "Likewise include a URL to the relevant website if the information you got was from searching the internet. "
    "You may consider the OECD guidelines below as helpful targets, but do NOT structure your response around them.\n\n"
)


# ---------------------
# LLM helper
# ---------------------
def _get_llm_response(prompt: str, context: str) -> str:
    try:
        return chat(
            system=SYSTEM_PROMPT,
            user=context + prompt,
            temperature=0.2,
            max_tokens=900,
        ).strip()
    except Exception as exc:  # noqa: BLE001
        logger.warning("LLM call failed, falling back to literal: %s", exc)
        return ""


# ---------------------
# Safe loaders
# ---------------------
def _rewind(handle: IO[bytes]) -> None:
    try:
        handle.seek(0)
    except Exception:
        pass


def _load_guidelines(file_obj: IO[bytes] | None) -> str:
    if not file_obj:
        return ""
    try:
        _rewind(file_obj)
        content = file_obj.read()
        _rewind(file_obj)
        try:
            return content.decode("utf-8").strip()
        except Exception:
            return content.decode("latin-1", errors="ignore").strip()
    except Exception:
        return ""


def _load_transcript(file_obj: IO[bytes] | None) -> str:
    if not file_obj:
        return ""
    try:
        _rewind(file_obj)
        doc = Document(file_obj)
        return "\n".join(p.text for p in doc.paragraphs)
    except Exception:
        return ""


def _load_pdf(file_obj: IO[bytes] | None) -> str:
    if not file_obj:
        return ""
    pages: List[str] = []
    tables: List[str] = []
    try:
        _rewind(file_obj)
        with pdfplumber.open(file_obj) as pdf:
            for i, page in enumerate(pdf.pages, start=1):
                text = page.extract_text() or ""
                pages.append(f"--- Page {i} ---\n{text}")
                for table in page.extract_tables() or []:
                    try:
                        df = pd.DataFrame(table[1:], columns=table[0])
                        tables.append(f"--- Page {i} table ---\n{df.to_csv(index=False)}")
                    except Exception:
                        continue
        _rewind(file_obj)
        return "\n\n".join(pages + tables)
    except Exception:
        return ""


# ---------------------
# Excel placeholder resolution
# ---------------------
def _load_and_annotate_replacements(excel_file: IO[bytes] | None, context: str) -> Dict[str, str]:
    """
    Reads replacements from an Excel sheet where:
      - Column D = placeholder key
      - Column C = literal value (used if E is blank)
      - Column E = prompt for LLM (used if present; can reference prior placeholders)
      - Column G (7) will be written with the resolved value (best-effort)
    """
    if not excel_file:
        return {}
    try:
        _rewind(excel_file)
        wb = openpyxl.load_workbook(excel_file)
    except Exception:
        return {}

    try:
        ws = wb.active
        headers = [str(c.value).strip().lower() if c.value is not None else "" for c in ws[1]]

        def _find_col(names: tuple[str, ...], default_idx: int) -> int:
            for name in names:
                if name in headers:
                    return headers.index(name) + 1
            return default_idx

        # Support both the legacy C/D/E sheet contract and the newer named
        # local-file-updater contract.
        if {"old_value", "new_value"}.issubset(set(headers)):
            literal_col = _find_col(("new_value",), 4)
            placeholder_col = _find_col(("old_value",), 2)
            prompt_col = _find_col(("prompt",), 3)
        elif "placeholder" in headers:
            literal_col = _find_col(("literal", "value", "new_value"), 1)
            placeholder_col = _find_col(("placeholder", "token", "old_value"), 2)
            prompt_col = _find_col(("prompt",), 3)
        else:
            literal_col = 3
            placeholder_col = 4
            prompt_col = 5

        replacements: Dict[str, str] = {}
        for r in range(2, ws.max_row + 1):
            cell_literal = ws.cell(row=r, column=literal_col)
            cell_placeholder = ws.cell(row=r, column=placeholder_col)
            cell_prompt = ws.cell(row=r, column=prompt_col)

            placeholder = cell_placeholder.value
            if not placeholder:
                continue
            ph = str(placeholder)

            if cell_prompt and cell_prompt.value and str(cell_prompt.value).strip():
                raw = str(cell_prompt.value)
                for k, v in replacements.items():
                    raw = raw.replace(k, v)
                value = _get_llm_response(raw, context) or str(cell_literal.value or "")
            else:
                value = str(cell_literal.value or "")

            try:
                ws.cell(row=r, column=7, value=value)
            except Exception:
                pass

            replacements[ph] = value

        try:
            wb.save(excel_file)
        except Exception:
            # best-effort; it's okay if we can't persist back to the uploaded stream
            pass

        return replacements
    except Exception:
        return {}
    finally:
        try:
            _rewind(excel_file)
        except Exception:
            pass


# ---------------------
# DOCX helpers
# ---------------------
def _enable_field_update_on_open(doc: Document) -> None:
    settings = doc.settings.element
    update_fields = settings.find(qn("w:updateFields"))
    if update_fields is None:
        update_fields = OxmlElement("w:updateFields")
        settings.append(update_fields)
    update_fields.set(qn("w:val"), "true")


def _replace_in_paragraph(paragraph, replacements: Dict[str, str]) -> int:
    if not replacements:
        return 0

    repl = {str(k): ("" if v is None else str(v)) for k, v in replacements.items()}
    p_elm = paragraph._p
    ns = p_elm.nsmap or {
        "w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main",
        "xml": "http://www.w3.org/XML/1998/namespace",
    }
    t_nodes = p_elm.findall(".//w:t", namespaces=ns)
    if not t_nodes:
        return 0

    originals = [(t, t.text or "") for t in t_nodes]
    full = "".join(txt for _, txt in originals)
    if not full or not any(k in full for k in repl.keys()):
        return 0

    new_full = full
    count = 0
    for ph, val in repl.items():
        if ph in new_full:
            count += new_full.count(ph)
            new_full = new_full.replace(ph, val)

    if new_full == full:
        return 0

    lengths = [len(txt) for _, txt in originals]
    pos = 0
    n = len(originals)
    for i in range(n):
        t, _oldtxt = originals[i]
        take = lengths[i] if i < n - 1 else max(0, len(new_full) - pos)
        segment = new_full[pos : pos + take] if take >= 0 else ""
        t.text = segment
        pos += lengths[i] if i < n - 1 else len(new_full) - pos
        if segment and (segment[0].isspace() or segment[-1].isspace()):
            t.set(qn("xml:space"), "preserve")
    return count


def _replace_first_page_placeholders_docx(doc: Document, replacements: Dict[str, str]) -> int:
    count = 0
    seen = False
    br_tag = qn("w:br")
    typ = qn("w:type")
    for p in doc.paragraphs:
        count += _replace_in_paragraph(p, replacements)
        for r in p.runs:
            for child in r._element:
                if child.tag == br_tag and child.get(typ) == "page":
                    seen = True
                    break
            if seen:
                break
        if seen:
            break
    return count


def _replace_placeholders_docx(doc: Document, replacements: Dict[str, str]) -> int:
    count = 0
    seen = False
    br_tag = qn("w:br")
    for p in doc.paragraphs:
        if not seen:
            for r in p.runs:
                for br in r._element.findall(br_tag):
                    if br.get(qn("w:type")) == "page":
                        seen = True
                        break
                if seen:
                    break
            if not seen:
                continue
        count += _replace_in_paragraph(p, replacements)

    for tbl in doc.tables:
        for row in tbl.rows:
            for cell in row.cells:
                for paragraph in cell.paragraphs:
                    count += _replace_in_paragraph(paragraph, replacements)

    for sec in doc.sections:
        if sec.header:
            for p in sec.header.paragraphs:
                count += _replace_in_paragraph(p, replacements)
        if sec.footer:
            for p in sec.footer.paragraphs:
                count += _replace_in_paragraph(p, replacements)
    return count


def _extract_docx_text(doc: Document) -> str:
    parts: List[str] = []

    def add(text: str) -> None:
        if text:
            parts.append(text)

    for sec in doc.sections:
        for p in sec.header.paragraphs:
            add(p.text)
        for table in sec.header.tables:
            for row in table.rows:
                add(" | ".join(cell.text for cell in row.cells))

    for p in doc.paragraphs:
        add(p.text)
    for table in doc.tables:
        for row in table.rows:
            add(" | ".join(cell.text for cell in row.cells))

    for sec in doc.sections:
        for p in sec.footer.paragraphs:
            add(p.text)
        for table in sec.footer.tables:
            for row in table.rows:
                add(" | ".join(cell.text for cell in row.cells))

    return "\n".join(parts)


def _normalize_text_for_comparison(text: str) -> str:
    return re.sub(r"\s+", " ", text or "").strip().lower()


def _is_materially_identical(before: str, after: str) -> bool:
    before_norm = _normalize_text_for_comparison(before)
    after_norm = _normalize_text_for_comparison(after)
    if not before_norm and not after_norm:
        return True
    if before_norm == after_norm:
        return True
    return SequenceMatcher(None, before_norm, after_norm).ratio() >= 0.995


def _infer_target_year(replacements: Dict[str, str]) -> int | None:
    candidates: list[int] = []
    for value in replacements.values():
        for match in re.finditer(r"\b(20\d{2}|19\d{2})\b", str(value or "")):
            candidates.append(int(match.group(1)))
    return max(candidates) if candidates else None


def _detect_stale_year_labels(text: str, target_year: int | None) -> list[str]:
    if not target_year:
        return []
    previous_year = target_year - 1
    checks = [
        f"Financial Year {previous_year}",
        f"FY{previous_year}",
        f"FY {previous_year}",
        f"31 December {previous_year}",
        f"{previous_year} (EUR)",
    ]
    offenders: list[str] = []
    for line in re.split(r"[\r\n]+", text or ""):
        normalized = re.sub(r"\s+", " ", line).strip()
        if not normalized:
            continue
        for check in checks:
            if check in normalized and check not in offenders:
                offenders.append(check)
    return offenders


def _is_recognized_placeholder_token(token: str) -> bool:
    token = str(token or "").strip()
    if not token:
        return False
    if re.fullmatch(r"FY\s?\d{4}", token, flags=re.I) or re.fullmatch(r"\d{4}", token):
        return False
    if re.search(r"(\{\{.+\}\}|<<.+>>|\[\[.+\]\]|\$\{.+\}|%%.+%%)", token):
        return True
    return bool(re.fullmatch(r"[A-Z][A-Z0-9_]{2,}", token))


def _has_recognized_placeholders(template_text: str, replacements: Dict[str, str]) -> bool:
    return any(
        _is_recognized_placeholder_token(key) and str(key) in template_text
        for key in replacements.keys()
    )


def _validate_docx_generation(
    before_text: str,
    after_text: str,
    replacement_count: int,
    replacements: Dict[str, str],
) -> None:
    if replacement_count == 0:
        raise TransferPricingValidationError(
            "No placeholders were replaced in the uploaded DOCX. This appears to be a prior-year roll-forward, "
            "not a real placeholder template. Use the local-file-updater pipeline for prior-year local files."
        )
    if _is_materially_identical(before_text, after_text):
        raise TransferPricingValidationError(
            "The generated DOCX is materially identical to the uploaded DOCX. Generation was stopped to avoid "
            "returning an unchanged prior-year local file."
        )
    stale = _detect_stale_year_labels(after_text, _infer_target_year(replacements))
    if stale:
        raise TransferPricingValidationError(
            "The generated DOCX still contains stale prior-year labels: "
            f"{', '.join(stale)}. Review the variables or use the local-file-updater pipeline."
        )


# ---------------------
# PPTX helpers
# ---------------------
def _pptx_replace_text_in_paragraph(paragraph, replacements: Dict[str, str]) -> None:
    full = (
        "".join(run.text for run in paragraph.runs)
        if getattr(paragraph, "runs", None)
        else getattr(paragraph, "text", "")
    )
    for ph, val in replacements.items():
        if ph in full:
            full = full.replace(ph, val)
    paragraph.text = full


def _pptx_replace_in_text_frame(text_frame, replacements: Dict[str, str]) -> None:
    if not text_frame:
        return
    for para in text_frame.paragraphs:
        _pptx_replace_text_in_paragraph(para, replacements)


def _pptx_replace_in_table(table, replacements: Dict[str, str]) -> None:
    if not table:
        return
    for row in table.rows:
        for cell in row.cells:
            if getattr(cell, "text_frame", None):
                _pptx_replace_in_text_frame(cell.text_frame, replacements)


def _pptx_replace_in_shape(shape, replacements: Dict[str, str]) -> None:
    if getattr(shape, "has_text_frame", False) and getattr(shape, "text_frame", None):
        _pptx_replace_in_text_frame(shape.text_frame, replacements)

    if getattr(shape, "has_table", False) and getattr(shape, "table", None):
        _pptx_replace_in_table(shape.table, replacements)

    if getattr(shape, "has_chart", False):
        try:
            chart = shape.chart
            if getattr(chart, "has_title", False):
                _pptx_replace_in_text_frame(chart.chart_title.text_frame, replacements)
        except Exception:
            pass

    if getattr(shape, "shape_type", None) == MSO_SHAPE_TYPE.GROUP:
        for sub in shape.shapes:
            _pptx_replace_in_shape(sub, replacements)


def _replace_first_slide_placeholders_pptx(prs: Presentation, replacements: Dict[str, str]) -> None:
    if not getattr(prs, "slides", None):
        return
    slide = prs.slides[0]
    for shp in slide.shapes:
        _pptx_replace_in_shape(shp, replacements)
    if getattr(slide, "has_notes_slide", False) and slide.has_notes_slide:
        notes = slide.notes_slide
        if hasattr(notes, "notes_text_frame") and notes.notes_text_frame is not None:
            _pptx_replace_in_text_frame(notes.notes_text_frame, replacements)


def _replace_placeholders_pptx(prs: Presentation, replacements: Dict[str, str], start_slide_index: int = 1) -> None:
    for idx, slide in enumerate(prs.slides):
        if idx < start_slide_index:
            continue
        for shp in slide.shapes:
            _pptx_replace_in_shape(shp, replacements)
        if getattr(slide, "has_notes_slide", False) and slide.has_notes_slide:
            notes = slide.notes_slide
            if hasattr(notes, "notes_text_frame") and notes.notes_text_frame is not None:
                _pptx_replace_in_text_frame(notes.notes_text_frame, replacements)


# ---------------------
# Fallback DOCX
# ---------------------
def _build_fallback_docx(replacements: Dict[str, str], context: str) -> str:
    doc = Document()
    doc.add_heading("Transfer Pricing Output (Fallback)", level=1)

    if replacements:
        doc.add_heading("Resolved Placeholders", level=2)
        tbl = doc.add_table(rows=1, cols=2)
        hdr = tbl.rows[0].cells
        hdr[0].text = "Placeholder"
        hdr[1].text = "Value"
        for k, v in replacements.items():
            row = tbl.add_row().cells
            row[0].text = str(k)
            row[1].text = str(v)
    else:
        doc.add_paragraph("No replacements were generated (missing or empty Excel input).")

    if context:
        doc.add_heading("Context (truncated)", level=2)
        doc.add_paragraph(context[:4000])

    _enable_field_update_on_open(doc)
    out = tempfile.NamedTemporaryFile(delete=False, suffix=".docx")
    doc.save(out.name)
    return out.name


# ---------------------
# Entry point
# ---------------------
def generate_transfer_pricing(files: Dict[str, IO[bytes]]) -> str:
    """
    Accepts named files: guidelines, transcript, pdf, excel, template.
    Returns path to a filled DOCX/PPTX (or fallback DOCX).
    """
    guidelines = files.get("guidelines")
    transcript = files.get("transcript")
    pdf = files.get("pdf")
    excel = files.get("excel")
    template = files.get("template")

    context_parts: List[str] = []
    for chunk in (_load_guidelines(guidelines), _load_transcript(transcript), _load_pdf(pdf)):
        if chunk:
            context_parts.append(chunk)
    context = "\n\n".join(context_parts)

    replacements = _load_and_annotate_replacements(excel, context)

    template_name = (getattr(template, "name", "") or getattr(template, "filename", "") or "").lower()
    is_pptx = template_name.endswith(".pptx") if template else False
    is_docx = template_name.endswith(".docx") if template else False

    if not template:
        return _build_fallback_docx(replacements, context)

    if is_pptx:
        try:
            _rewind(template)
            prs = Presentation(template)
        except Exception:
            return _build_fallback_docx(replacements, context)
        _replace_first_slide_placeholders_pptx(prs, replacements)
        _replace_placeholders_pptx(prs, replacements, start_slide_index=1)
        out = tempfile.NamedTemporaryFile(delete=False, suffix=".pptx")
        prs.save(out.name)
        return out.name

    if is_docx:
        try:
            _rewind(template)
            doc = Document(template)
        except Exception:
            return _build_fallback_docx(replacements, context)

        before_text = _extract_docx_text(doc)
        if not _has_recognized_placeholders(before_text, replacements):
            raise TransferPricingValidationError(
                "No placeholders were replaced in the uploaded DOCX. This appears to be a prior-year roll-forward, "
                "not a real placeholder template. Use the local-file-updater pipeline for prior-year local files."
            )
        replacement_count = _replace_first_page_placeholders_docx(doc, replacements)
        replacement_count += _replace_placeholders_docx(doc, replacements)
        _enable_field_update_on_open(doc)
        after_text = _extract_docx_text(doc)
        _validate_docx_generation(before_text, after_text, replacement_count, replacements)

        out = tempfile.NamedTemporaryFile(delete=False, suffix=".docx")
        doc.save(out.name)
        return out.name

    return _build_fallback_docx(replacements, context)
