from __future__ import annotations

import json
import asyncio
import io
import logging
import math
import re
import uuid
import zipfile
from datetime import datetime
from pathlib import Path
from typing import Any, AsyncGenerator, Dict, List, Optional
from urllib.parse import urlparse

import pdfplumber
from PyPDF2 import PdfReader, PdfWriter
from PyPDF2.generic import ArrayObject, DictionaryObject, FloatObject, NameObject, TextStringObject
from docx import Document
from fastapi import APIRouter, File, HTTPException, Request, UploadFile
from fastapi.responses import StreamingResponse
from lxml import etree
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_AUTO_SHAPE_TYPE
from pptx.util import Inches
from sse_starlette.sse import EventSourceResponse

from app.core.llm_client import chat
from app.services.docx_generator import markdown_to_docx
from app.services.research.web_search import web_search

router = APIRouter()
logger = logging.getLogger(__name__)

BASE_DIR = Path(__file__).resolve().parents[3]
DATA_DIR = BASE_DIR / "data" / "reviewer"
UPLOAD_DIR = DATA_DIR / "uploads"
IR_DIR = DATA_DIR / "ir"
REVIEW_DIR = DATA_DIR / "reviews"
DOCUMENT_DIR = DATA_DIR / "documents"
REVIEW_TEMPLATE_CANDIDATES = [
    Path(__file__).resolve().parents[3] / "Tax Memo Template.docx",
    Path(__file__).resolve().parents[3] / "COMPANY ADVISORY - Tax Memo Template.docx",
]

for path in (DATA_DIR, UPLOAD_DIR, IR_DIR, REVIEW_DIR, DOCUMENT_DIR):
    path.mkdir(parents=True, exist_ok=True)

ALLOWED_EXTENSIONS = {".pdf", ".docx", ".pptx"}

REVIEW_STORE: Dict[str, Dict[str, Any]] = {}
DOCUMENT_STORE: Dict[str, Dict[str, Any]] = {}

STEP_CATALOG = [
    {"id": "parse", "label": "Ingestion + tax normalization"},
    {"id": "partner_scan", "label": "Senior tax quick scan"},
    {"id": "technical", "label": "Tax reasoning pack"},
    {"id": "evidence", "label": "Claim/source support pack"},
    {"id": "verify", "label": "Authority hierarchy check"},
    {"id": "risk", "label": "Limitations and review triggers"},
    {"id": "readiness", "label": "Client-work readiness"},
    {"id": "quality", "label": "Output quality and usability"},
    {"id": "pack", "label": "Review Pack"},
]


def _event(event: str, data: Dict[str, Any]) -> Dict[str, Any]:
    return {"event": event, "data": json.dumps(data, ensure_ascii=False)}


def _new_id(prefix: str) -> str:
    return f"{prefix}_{uuid.uuid4().hex}"


def _review_state_path(review_id: str) -> Path:
    return REVIEW_DIR / f"{review_id}.json"


def _document_state_path(doc_id: str) -> Path:
    return DOCUMENT_DIR / f"{doc_id}.json"


def _persist_document_state(doc: Dict[str, Any]) -> None:
    path = _document_state_path(doc["id"])
    path.write_text(json.dumps(doc, ensure_ascii=False, indent=2), encoding="utf-8")


def _load_document_state(doc_id: str) -> Optional[Dict[str, Any]]:
    if doc_id in DOCUMENT_STORE:
        return DOCUMENT_STORE[doc_id]
    path = _document_state_path(doc_id)
    if not path.exists():
        return None
    try:
        doc = json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return None
    DOCUMENT_STORE[doc_id] = doc
    return doc


def _persist_review_state(review: Dict[str, Any]) -> None:
    path = _review_state_path(review["id"])
    path.write_text(json.dumps(review, ensure_ascii=False, indent=2), encoding="utf-8")


def _load_review_state(review_id: str) -> Optional[Dict[str, Any]]:
    if review_id in REVIEW_STORE:
        return REVIEW_STORE[review_id]
    path = _review_state_path(review_id)
    if not path.exists():
        return None
    try:
        review = json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return None
    REVIEW_STORE[review_id] = review
    return review


def _safe_filename(name: str) -> str:
    sanitized = re.sub(r"[^a-zA-Z0-9._-]", "_", name).strip("._")
    return sanitized or "upload"


async def _save_upload(file: UploadFile, dest: Path) -> None:
    with dest.open("wb") as handle:
        while True:
            chunk = await file.read(1024 * 1024)
            if not chunk:
                break
            handle.write(chunk)


def _summarize(text: str, limit: int = 220) -> str:
    cleaned = " ".join(text.split())
    if not cleaned:
        return ""
    if len(cleaned) <= limit:
        return cleaned
    return cleaned[: limit - 3].rstrip() + "..."


def _truncate_text(text: str, limit: int = 2000) -> str:
    if not text:
        return ""
    if len(text) <= limit:
        return text
    return text[: limit - 3].rstrip() + "..."


def _split_paragraphs(text: str) -> List[str]:
    parts = [chunk.strip() for chunk in re.split(r"\n\s*\n", text or "") if chunk.strip()]
    if not parts and text:
        return [text.strip()]
    return parts


def _split_sentences(text: str) -> List[str]:
    if not text:
        return []
    sentences = re.split(r"(?<=[.!?])\s+", text.strip())
    return [s.strip() for s in sentences if s.strip()]


def _has_any(text: str, keywords: List[str]) -> bool:
    lowered = text.lower()
    return any(keyword in lowered for keyword in keywords)


def _collect_text(blocks: List[Dict[str, Any]], limit: Optional[int] = None) -> str:
    selected = blocks if limit is None else blocks[:limit]
    return "\n".join(block.get("text", "") for block in selected if block.get("text"))


def _detect_jurisdictions(text: str) -> List[str]:
    hints = []
    lowered = text.lower()
    if "netherlands" in lowered or "dutch" in lowered or "belastingdienst" in lowered or re.search(r"\bnl\b", lowered):
        hints.append("Netherlands")
    if "eu " in lowered or "european union" in lowered or "europa" in lowered:
        hints.append("EU")
    if "treaty" in lowered:
        hints.append("Treaty")
    return list(dict.fromkeys(hints))


def _detect_doc_type(text: str, file_type: str) -> str:
    lowered = (text or "").lower()
    if file_type == "pptx":
        return "deck"
    if "memo" in lowered:
        return "memo"
    if "report" in lowered:
        return "report"
    if "opinion" in lowered:
        return "opinion"
    if "position paper" in lowered:
        return "position paper"
    return "document"


def _build_block(text: str, location: Dict[str, Any], block_type: str = "paragraph") -> Dict[str, Any]:
    return {
        "id": _new_id("block"),
        "type": block_type,
        "text": text,
        "summary": _summarize(text),
        "location": location,
    }


def _parse_pdf(file_path: Path) -> Dict[str, Any]:
    blocks: List[Dict[str, Any]] = []
    structure: List[Dict[str, Any]] = []
    with pdfplumber.open(str(file_path)) as pdf:
        for page_index, page in enumerate(pdf.pages):
            page_num = page_index + 1
            text = page.extract_text() or ""
            paragraphs = _split_paragraphs(text)
            for paragraph in paragraphs:
                blocks.append(
                    _build_block(
                        paragraph,
                        {"page": page_num, "paragraph": len(blocks) + 1},
                    )
                )
            structure.append(
                {
                    "id": f"page-{page_num}",
                    "title": f"Page {page_num}",
                    "type": "page",
                    "location": {"page": page_num},
                }
            )
    return {"structure": structure, "blocks": blocks, "structure_type": "pages"}


def _parse_docx(file_path: Path) -> Dict[str, Any]:
    doc = Document(str(file_path))
    blocks: List[Dict[str, Any]] = []
    structure: List[Dict[str, Any]] = []
    current_section = None
    for idx, para in enumerate(doc.paragraphs):
        text = para.text.strip()
        if not text:
            continue
        style_name = (para.style.name or "").lower() if para.style else ""
        is_heading = style_name.startswith("heading")
        if is_heading:
            section_id = f"section-{len(structure) + 1}"
            current_section = section_id
            structure.append(
                {
                    "id": section_id,
                    "title": text,
                    "type": "section",
                    "location": {"paragraph": idx + 1},
                }
            )
        blocks.append(
            _build_block(
                text,
                {"paragraph": idx + 1, "section": current_section},
            )
        )
    if not structure and blocks:
        structure.append({"id": "section-1", "title": "Document", "type": "section"})
    return {"structure": structure, "blocks": blocks, "structure_type": "sections"}


def _parse_pptx(file_path: Path) -> Dict[str, Any]:
    prs = Presentation(str(file_path))
    blocks: List[Dict[str, Any]] = []
    structure: List[Dict[str, Any]] = []
    for slide_index, slide in enumerate(prs.slides):
        slide_num = slide_index + 1
        title = ""
        body_lines: List[str] = []
        for shape in slide.shapes:
            if not shape.has_text_frame:
                continue
            text = shape.text.strip()
            if not text:
                continue
            if shape == slide.shapes.title or shape.name.lower().startswith("title"):
                title = text
            else:
                body_lines.append(text)
        content = "\n".join([title] + body_lines).strip()
        if content:
            blocks.append(
                _build_block(
                    content,
                    {"slide": slide_num},
                    block_type="slide",
                )
            )
        structure.append(
            {
                "id": f"slide-{slide_num}",
                "title": title or f"Slide {slide_num}",
                "type": "slide",
                "location": {"slide": slide_num},
            }
        )
    return {"structure": structure, "blocks": blocks, "structure_type": "slides"}


def _build_document_ir(doc: Dict[str, Any]) -> Dict[str, Any]:
    file_path = Path(doc["path"])
    suffix = file_path.suffix.lower()
    if suffix == ".pdf":
        parsed = _parse_pdf(file_path)
    elif suffix == ".docx":
        parsed = _parse_docx(file_path)
    elif suffix == ".pptx":
        parsed = _parse_pptx(file_path)
    else:
        raise ValueError(f"Unsupported file type: {suffix}")

    blocks = parsed["blocks"]
    structure = parsed["structure"]
    summary = {
        "block_count": len(blocks),
        "structure_count": len(structure),
        "structure_type": parsed["structure_type"],
    }
    return {
        "doc_id": doc["id"],
        "file_name": doc["name"],
        "file_type": suffix.lstrip("."),
        "metadata": doc.get("metadata", {}),
        "structure": structure,
        "blocks": blocks,
        "summary": summary,
    }


def _persist_ir(doc_id: str, doc_ir: Dict[str, Any]) -> str:
    path = IR_DIR / f"{doc_id}.json"
    with path.open("w", encoding="utf-8") as handle:
        json.dump(doc_ir, handle, ensure_ascii=False, indent=2)
    return str(path)


def _new_finding(
    *,
    severity: str,
    category: str,
    title: str,
    description: str,
    location: Optional[Dict[str, Any]] = None,
    evidence_snippets: Optional[List[str]] = None,
    recommended_fix: Optional[str] = None,
    proposed_text: Optional[str] = None,
    change_type: str = "replace",
    confidence: float = 0.6,
    needs_human_judgment: bool = False,
) -> Dict[str, Any]:
    return {
        "id": _new_id("finding"),
        "severity": severity,
        "category": category,
        "title": title,
        "description": description,
        "location": location or {},
        "evidence_snippets": evidence_snippets or [],
        "recommended_fix": recommended_fix or "",
        "proposed_text": proposed_text or "",
        "change_type": change_type,
        "confidence": confidence,
        "needs_human_judgment": needs_human_judgment,
    }


def _looks_like_template(path: Path) -> bool:
    try:
        doc = Document(str(path))
    except Exception:
        return False
    if doc.tables:
        return True
    return any(paragraph.text.strip() for paragraph in doc.paragraphs)


def _get_review_template_path() -> Optional[Path]:
    for path in REVIEW_TEMPLATE_CANDIDATES:
        if path.exists() and _looks_like_template(path):
            return path
    return None


def _run_structure_checks(doc_ir: Dict[str, Any]) -> List[Dict[str, Any]]:
    findings: List[Dict[str, Any]] = []
    titles = [s.get("title", "").lower() for s in doc_ir.get("structure", [])]
    if not any("executive summary" in t for t in titles):
        findings.append(
            _new_finding(
                severity="medium",
                category="structure",
                title="Missing Executive Summary",
                description="No executive summary section was detected in the document outline.",
                recommended_fix="Add a concise executive summary to align with firm templates.",
                confidence=0.72,
            )
        )
    if not any("conclusion" in t for t in titles):
        findings.append(
            _new_finding(
                severity="low",
                category="structure",
                title="Conclusion section not found",
                description="The outline does not include a clear conclusion or closing section.",
                recommended_fix="Add a conclusion that ties findings back to recommendations.",
                confidence=0.64,
            )
        )
    if doc_ir.get("summary", {}).get("structure_type") == "slides":
        for section in doc_ir.get("structure", []):
            title = section.get("title", "")
            if not title or title.lower().startswith("slide "):
                findings.append(
                    _new_finding(
                        severity="low",
                        category="structure",
                        title="Slide missing a descriptive title",
                        description="A slide without a meaningful title was detected.",
                        location=section.get("location", {}),
                        recommended_fix="Add a clear title to every slide for navigation.",
                        confidence=0.68,
                    )
                )
                break
    return findings


def _run_formatting_lint(doc_ir: Dict[str, Any]) -> List[Dict[str, Any]]:
    findings: List[Dict[str, Any]] = []
    for block in doc_ir.get("blocks", [])[:2000]:
        text = block.get("text", "")
        if "  " in text:
            findings.append(
                _new_finding(
                    severity="low",
                    category="formatting",
                    title="Double spacing detected",
                    description="Multiple consecutive spaces appear in the text block.",
                    location=block.get("location", {}),
                    evidence_snippets=[_summarize(text, 160)],
                    recommended_fix="Normalize spacing for consistent formatting.",
                    confidence=0.55,
                )
            )
            break
    return findings


def _classify_domains(blocks: List[Dict[str, Any]]) -> List[str]:
    vocab = {
        "Dutch Corporate Income Tax": [
            "corporate income",
            "vpb",
            "fiscal unity",
            "participation exemption",
            "earnings stripping",
            "anti-base erosion",
            "innovation box",
        ],
        "VAT / Indirect Tax": [
            "vat",
            "btw",
            "place of supply",
            "fixed establishment",
            "reverse charge",
            "input vat",
            "oss",
            "ioss",
        ],
        "Withholding Tax": [
            "withholding",
            "dividend tax",
            "beneficial owner",
            "treaty relief",
            "interest and royalties",
        ],
        "Transfer Pricing": [
            "transfer pricing",
            "master file",
            "local file",
            "benchmark",
            "functional analysis",
            "dempe",
            "apa",
        ],
        "International Tax": [
            "tax treaty",
            "permanent establishment",
            "principal purpose test",
            "treaty entitlement",
            "place of effective management",
        ],
        "Pillar Two": [
            "pillar two",
            "pillar 2",
            "globe",
            "qdmt",
            "minimum tax",
            "safe harbour",
        ],
        "Tax General": [
            "tax",
            "tax authority",
            "belastingdienst",
        ],
    }
    scores = {key: 0 for key in vocab}
    for block in blocks:
        text = block.get("text", "").lower()
        for domain, keywords in vocab.items():
            for keyword in keywords:
                if keyword in text:
                    scores[domain] += 1
    ranked = sorted(scores.items(), key=lambda item: item[1], reverse=True)
    return [domain for domain, score in ranked if score > 0] or ["Tax General"]


def _run_partner_quick_scan(doc_ir: Dict[str, Any]) -> List[Dict[str, Any]]:
    findings: List[Dict[str, Any]] = []
    blocks = doc_ir.get("blocks", [])
    early_text = _collect_text(blocks, limit=6)
    full_text = _collect_text(blocks)

    if not _has_any(full_text, ["scope", "out of scope", "deliverable", "objective", "purpose", "request"]):
        findings.append(
            _new_finding(
                severity="medium",
                category="partner_scan",
                title="Scope and deliverable not explicit",
                description="The document does not clearly state the scope, deliverable type, or engagement boundaries.",
                recommended_fix="Add a short scope and deliverable statement near the opening section.",
                confidence=0.66,
            )
        )

    if not _has_any(early_text, ["conclusion", "we conclude", "recommendation", "executive summary", "bottom line"]):
        findings.append(
            _new_finding(
                severity="high",
                category="partner_scan",
                title="Bottom line missing from opening section",
                description="No clear conclusion or executive summary was detected in the opening pages/slides.",
                recommended_fix="Add a concise bottom-line conclusion in the first section or slides 1-3.",
                confidence=0.72,
            )
        )

    if not _has_any(full_text, ["alternative", "options", "scenario", "considered"]):
        findings.append(
            _new_finding(
                severity="medium",
                category="partner_scan",
                title="Alternatives not articulated",
                description="The document does not mention alternative positions or why the chosen path was selected.",
                recommended_fix="Include a brief alternatives section and rationale.",
                confidence=0.6,
            )
        )

    if not _has_any(full_text, ["risk rating", "low risk", "medium risk", "high risk"]):
        findings.append(
            _new_finding(
                severity="high",
                category="partner_scan",
                title="Risk rating not stated",
                description="No explicit risk rating or defensibility level was detected.",
                recommended_fix="Add a risk rating (low/medium/high) and a brief justification.",
                confidence=0.7,
            )
        )

    if not _has_any(full_text, ["assumption", "assume", "reliance"]):
        findings.append(
            _new_finding(
                severity="medium",
                category="partner_scan",
                title="Key assumptions not explicit",
                description="The document does not explicitly list key assumptions or reliance statements.",
                recommended_fix="Add a short assumptions section and note reliance on client-provided data.",
                confidence=0.62,
            )
        )

    if _has_any(full_text, ["guarantee", "always", "never", "certainly"]) and not _has_any(
        full_text, ["subject to", "depending on", "may", "could"]
    ):
        findings.append(
            _new_finding(
                severity="high",
                category="partner_scan",
                title="Overly absolute language detected",
                description="The document uses absolute language without sufficient qualification.",
                recommended_fix="Soften absolute statements and add appropriate qualifiers.",
                confidence=0.7,
            )
        )

    return findings


def _run_technical_substance(doc_ir: Dict[str, Any]) -> List[Dict[str, Any]]:
    findings: List[Dict[str, Any]] = []
    blocks = doc_ir.get("blocks", [])
    full_text = _collect_text(blocks)
    has_numbers = bool(re.search(r"\b\d+[\d.,]*\b", full_text))
    has_units = _has_any(full_text, ["%", "percent", "eur", "usd", "gbp", "basis points", "bp"])

    if not _has_any(full_text, ["facts", "assumptions", "interpretation"]):
        findings.append(
            _new_finding(
                severity="medium",
                category="technical",
                title="Facts vs assumptions not separated",
                description="Facts, assumptions, and interpretations are not clearly delineated.",
                recommended_fix="Add separate sections or labels for facts, assumptions, and interpretations.",
                confidence=0.66,
            )
        )

    if not _has_any(full_text, ["issue", "rule", "analysis", "conclusion", "facts"]):
        findings.append(
            _new_finding(
                severity="high",
                category="technical",
                title="Logic chain not explicit",
                description="A clear Issue -> Rule -> Analysis -> Conclusion flow was not detected.",
                recommended_fix="Reframe the analysis using an IRAC or structured logic chain.",
                confidence=0.7,
            )
        )

    if not _has_any(full_text, ["counter", "however", "challenge", "edge case", "risk of challenge"]):
        findings.append(
            _new_finding(
                severity="medium",
                category="technical",
                title="Counterarguments not addressed",
                description="Potential counterarguments or edge cases are not explicitly discussed.",
                recommended_fix="Add a short counterargument or risk section.",
                confidence=0.6,
            )
        )

    if has_numbers and not has_units:
        findings.append(
            _new_finding(
                severity="high",
                category="technical",
                title="Quantification lacks units",
                description="Numeric values appear without clear units, currency, or time periods.",
                recommended_fix="Ensure all numeric values include units and periods.",
                confidence=0.7,
            )
        )

    if not _has_any(full_text, ["article", "directive", "regulation", "case law", "guidance", "tax treaty"]):
        findings.append(
            _new_finding(
                severity="high",
                category="technical",
                title="Legal basis not cited",
                description="No explicit legal basis or authority references were detected.",
                recommended_fix="Add citations to relevant legislation, guidance, or case law.",
                confidence=0.72,
            )
        )

    if not _has_any(full_text, ["netherlands", "dutch", "eu", "european union", "treaty"]):
        findings.append(
            _new_finding(
                severity="medium",
                category="technical",
                title="Jurisdiction not explicit",
                description="The document does not specify the applicable jurisdiction or regime.",
                recommended_fix="Explicitly note the jurisdiction (e.g., NL, EU, treaty) in scope.",
                confidence=0.68,
            )
        )

    return findings


def _run_risk_governance(doc_ir: Dict[str, Any]) -> List[Dict[str, Any]]:
    findings: List[Dict[str, Any]] = []
    full_text = _collect_text(doc_ir.get("blocks", []))

    if not _has_any(full_text, ["limitation", "limitations", "reliance", "client provided", "not audited"]):
        findings.append(
            _new_finding(
                severity="high",
                category="risk",
                title="Limitations and reliance statements missing",
                description="No explicit limitations or reliance-on-client-data statements were detected.",
                recommended_fix="Add a limitations section covering data reliance and scope limits.",
                confidence=0.7,
            )
        )

    if not _has_any(full_text, ["intended use", "internal", "distribution", "confidential"]):
        findings.append(
            _new_finding(
                severity="medium",
                category="risk",
                title="Intended use/distribution not stated",
                description="The intended audience or distribution restrictions are not explicit.",
                recommended_fix="Add intended use and distribution wording.",
                confidence=0.64,
            )
        )

    if not _has_any(full_text, ["likely", "possible", "more likely than not", "uncertain"]):
        findings.append(
            _new_finding(
                severity="medium",
                category="risk",
                title="Uncertainty posture not explicit",
                description="The document does not clearly label uncertainty levels for judgment calls.",
                recommended_fix="Add probability qualifiers to uncertain conclusions.",
                confidence=0.6,
            )
        )

    if not _has_any(full_text, ["conflict", "independence", "independent review"]):
        findings.append(
            _new_finding(
                severity="low",
                category="risk",
                title="Independence/conflict checks not referenced",
                description="No independence or conflict of interest language was detected.",
                recommended_fix="Reference independence/conflict checks where applicable.",
                confidence=0.55,
            )
        )

    return findings


def _run_client_readiness(doc_ir: Dict[str, Any]) -> List[Dict[str, Any]]:
    findings: List[Dict[str, Any]] = []
    full_text = _collect_text(doc_ir.get("blocks", []))

    if not _has_any(full_text, ["next steps", "action", "owner", "timeline", "implementation"]):
        findings.append(
            _new_finding(
                severity="high",
                category="readiness",
                title="No clear client actions or next steps",
                description="Client actions, owners, or timelines are not clearly stated.",
                recommended_fix="Add a next-steps section with owners and timing.",
                confidence=0.7,
            )
        )

    if not _has_any(full_text, ["decision", "approve", "choose", "determine"]):
        findings.append(
            _new_finding(
                severity="medium",
                category="readiness",
                title="Decision points not explicit",
                description="The document does not clearly state what the client must decide.",
                recommended_fix="Add explicit decision points in the conclusion or action plan.",
                confidence=0.62,
            )
        )

    return findings


def _run_quality_presentation(doc_ir: Dict[str, Any]) -> List[Dict[str, Any]]:
    findings: List[Dict[str, Any]] = []
    blocks = doc_ir.get("blocks", [])
    full_text = _collect_text(blocks)

    findings.extend(_run_structure_checks(doc_ir))

    placeholder_patterns = re.compile(r"\b(TBD|TODO|FIXME|TBC|XX+)\b", re.IGNORECASE)
    for block in blocks[:2000]:
        text = block.get("text", "")
        if placeholder_patterns.search(text):
            findings.append(
                _new_finding(
                    severity="high",
                    category="quality",
                    title="Drafting placeholder detected",
                    description="Draft placeholders or incomplete markers remain in the document.",
                    location=block.get("location", {}),
                    evidence_snippets=[_summarize(text, 160)],
                    recommended_fix="Resolve placeholders and remove drafting artifacts.",
                    confidence=0.74,
                )
            )
            break

    if not _has_any(full_text, ["executive summary", "summary"]):
        findings.append(
            _new_finding(
                severity="medium",
                category="quality",
                title="Executive summary not obvious",
                description="The document does not clearly present an executive summary section.",
                recommended_fix="Add a concise executive summary near the start.",
                confidence=0.6,
            )
        )

    findings.extend(_run_formatting_lint(doc_ir))
    return findings


def _run_evidence_pack(doc_ir: Dict[str, Any], claims: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    findings: List[Dict[str, Any]] = []
    full_text = _collect_text(doc_ir.get("blocks", []))
    has_numbers = bool(re.search(r"\b\d+[\d.,]*\b", full_text))

    if has_numbers and not claims:
        findings.append(
            _new_finding(
                severity="high",
                category="evidence",
                title="Quantitative claims lack citations",
                description="Numeric statements appear in the document but no claims were extracted for citation checks.",
                recommended_fix="Identify key numeric claims and attach primary-source citations.",
                confidence=0.7,
            )
        )

    return findings


def _count_findings(findings: List[Dict[str, Any]], category: str) -> int:
    return len([f for f in findings if f.get("category") == category])


def _normalize_pack(value: str) -> str:
    if not value:
        return "quality"
    lowered = value.strip().lower()
    if lowered in {"partner_scan", "technical", "evidence", "risk", "readiness", "quality", "formatting"}:
        return lowered
    if lowered in {"partner", "quick_scan", "scan"}:
        return "partner_scan"
    if lowered in {"tech", "substance"}:
        return "technical"
    if lowered in {"presentation", "style"}:
        return "quality"
    return "quality"


def _normalize_severity(value: str) -> str:
    if not value:
        return "medium"
    lowered = value.strip().lower()
    if lowered in {"blocker", "critical"}:
        return "high"
    if lowered in {"high", "medium", "low"}:
        return lowered
    return "medium"


def _sample_blocks(blocks: List[Dict[str, Any]], max_items: int = 40) -> List[Dict[str, Any]]:
    if len(blocks) <= max_items:
        return blocks
    head = blocks[:25]
    middle_start = max(len(blocks) // 2 - 3, 0)
    middle = blocks[middle_start : middle_start + 6]
    tail = blocks[-9:]
    seen = set()
    sampled: List[Dict[str, Any]] = []
    for block in head + middle + tail:
        block_id = block.get("id")
        if block_id in seen:
            continue
        seen.add(block_id)
        sampled.append(block)
        if len(sampled) >= max_items:
            break
    return sampled


def _chunk_blocks(blocks: List[Dict[str, Any]], size: int) -> List[List[Dict[str, Any]]]:
    return [blocks[index : index + size] for index in range(0, len(blocks), size)]


def _llm_review_chunk(
    blocks: List[Dict[str, Any]],
    *,
    file_type: str,
    doc_type: str,
    domains: List[str],
    jurisdictions: List[str],
    section_titles: Dict[str, str],
) -> List[Dict[str, Any]]:
    payload_blocks: List[Dict[str, Any]] = []
    block_lookup = {}
    for block in blocks:
        block_id = block.get("id")
        if not block_id:
            continue
        block_lookup[block_id] = block
        location = block.get("location", {})
        section_title = ""
        section_id = location.get("section")
        if section_id and section_id in section_titles:
            section_title = section_titles[section_id]
        payload_blocks.append(
            {
                "id": block_id,
                "type": block.get("type"),
                "location": location,
                "section_title": section_title,
                "text": _truncate_text(block.get("text", ""), 2200),
            }
        )

    if not payload_blocks:
        return []

    context = {
        "file_type": file_type,
        "doc_type": doc_type,
        "domains": domains,
        "jurisdictions": jurisdictions,
    }
    system_prompt = (
        "You are a senior tax/consulting partner. Review each block critically for client readiness, "
        "technical defensibility, and presentation quality. Be direct and conservative. Output JSON only."
    )
    rubric = (
        "Rubric packs:\n"
        "partner_scan: ask/scope, bottom line up front, risk rating, assumptions, alternatives, tone.\n"
        "technical: facts vs assumptions, logic chain, legal basis, jurisdiction accuracy, quant consistency.\n"
        "evidence: citation coverage, authority posture, claim sourcing quality.\n"
        "risk: limitations, reliance, uncertainty framing, intended use, governance.\n"
        "readiness: decisions, next steps, implementation feasibility.\n"
        "quality: structure, clarity, formatting, drafting artifacts.\n"
    )
    user_prompt = (
        f"DOC_CONTEXT:\n{json.dumps(context, ensure_ascii=False)}\n\n"
        f"BLOCKS:\n{json.dumps(payload_blocks, ensure_ascii=False)}\n\n"
        f"{rubric}\n"
        "Return JSON with key 'findings' as an array. Each item must include:\n"
        "- block_id\n"
        "- pack (partner_scan|technical|evidence|risk|readiness|quality|formatting)\n"
        "- severity (blocker|high|medium|low)\n"
        "- title\n"
        "- description\n"
        "- recommendation\n"
        "- proposed_text (rewrite the block text in a client-ready way)\n"
        "- change_type (replace|insert_after)\n"
        "- needs_human_judgment (true/false)\n"
        "Provide at most 2 findings per block. If a block is fine, omit it."
    )
    try:
        response = chat(
            system=system_prompt,
            user=user_prompt,
            temperature=0.2,
            max_tokens=1600,
            json_mode=True,
        )
    except Exception as exc:  # noqa: BLE001
        logger.warning("LLM block review failed: %s", exc)
        return []

    try:
        parsed = json.loads(response or "{}")
    except Exception:
        return []
    items = parsed.get("findings") if isinstance(parsed, dict) else parsed
    if not isinstance(items, list):
        return []

    findings: List[Dict[str, Any]] = []
    for item in items:
        if not isinstance(item, dict):
            continue
        block_id = item.get("block_id")
        if not block_id or block_id not in block_lookup:
            continue
        block = block_lookup[block_id]
        category = _normalize_pack(str(item.get("pack") or "quality"))
        severity = _normalize_severity(str(item.get("severity") or "medium"))
        proposed_text = str(item.get("proposed_text") or "").strip()
        if proposed_text:
            proposed_text = _truncate_text(proposed_text, 4000)
        change_type = str(item.get("change_type") or "replace").strip().lower()
        if change_type not in {"replace", "insert_after"}:
            change_type = "replace"
        findings.append(
            _new_finding(
                severity=severity,
                category=category,
                title=str(item.get("title") or "Review issue"),
                description=str(item.get("description") or ""),
                location=block.get("location") or {},
                recommended_fix=str(item.get("recommendation") or ""),
                proposed_text=proposed_text,
                change_type=change_type,
                confidence=0.6,
                needs_human_judgment=bool(item.get("needs_human_judgment")),
            )
        )
    return findings


def _llm_gap_analysis(
    doc_ir: Dict[str, Any],
    domains: List[str],
    jurisdictions: List[str],
) -> List[Dict[str, Any]]:
    structure = doc_ir.get("structure", [])
    blocks = doc_ir.get("blocks", [])
    sample = _sample_blocks(blocks)
    payload = {
        "file_type": doc_ir.get("file_type"),
        "summary": doc_ir.get("summary", {}),
        "domains": domains,
        "jurisdictions": jurisdictions,
        "structure": [
            {
                "title": section.get("title"),
                "type": section.get("type"),
                "location": section.get("location", {}),
            }
            for section in structure
        ],
        "sample_blocks": [
            {
                "summary": block.get("summary"),
                "location": block.get("location", {}),
            }
            for block in sample
        ],
    }
    system_prompt = (
        "You are a senior tax/consulting partner performing a missing-items audit. "
        "Identify missing or weak elements using ONLY the provided document map. "
        "Return JSON only."
    )
    rubric = (
        "Rubric packs:\n"
        "partner_scan: scope/ask, bottom line up front, risk rating, assumptions, alternatives.\n"
        "technical: facts vs assumptions, logic chain (Issue->Rule->Analysis->Conclusion), legal basis, jurisdiction.\n"
        "evidence: citation coverage, claims ledger completeness, sourcing quality.\n"
        "risk: limitations, reliance, intended use/distribution, uncertainty posture, conflicts.\n"
        "readiness: next steps, decision points, implementation plan.\n"
        "quality: executive summary, structure, tone, drafting artifacts.\n"
    )
    user_prompt = (
        f"DOCUMENT_MAP:\n{json.dumps(payload, ensure_ascii=False)}\n\n"
        f"{rubric}\n"
        "Return JSON with key 'missing' as an array. Each item must include:\n"
        "- pack (partner_scan|technical|evidence|risk|readiness|quality)\n"
        "- severity (blocker|high|medium|low)\n"
        "- title\n"
        "- description\n"
        "- recommendation\n"
        "- needs_human_judgment (true/false)\n"
    )
    try:
        response = chat(
            system=system_prompt,
            user=user_prompt,
            temperature=0.1,
            max_tokens=900,
            json_mode=True,
        )
    except Exception as exc:  # noqa: BLE001
        logger.warning("LLM gap analysis failed: %s", exc)
        return []

    try:
        parsed = json.loads(response or "{}")
    except Exception:
        return []

    items = parsed.get("missing") if isinstance(parsed, dict) else parsed
    if not isinstance(items, list):
        return []

    findings: List[Dict[str, Any]] = []
    for item in items:
        if not isinstance(item, dict):
            continue
        category = (item.get("pack") or "").strip().lower()
        if category not in {"partner_scan", "technical", "evidence", "risk", "readiness", "quality"}:
            category = "quality"
        severity = _normalize_severity(str(item.get("severity") or "medium"))
        findings.append(
            _new_finding(
                severity=severity,
                category=category,
                title=str(item.get("title") or "Missing element"),
                description=str(item.get("description") or ""),
                recommended_fix=str(item.get("recommendation") or ""),
                confidence=0.58,
                needs_human_judgment=bool(item.get("needs_human_judgment")),
            )
        )
    return findings


def _extract_claims(doc_ir: Dict[str, Any], limit: int = 40) -> List[Dict[str, Any]]:
    claims: List[Dict[str, Any]] = []
    seen = set()
    regulatory_terms = [
        "article",
        "regulation",
        "directive",
        "section",
        "act",
        "law",
        "code",
        "case law",
        "guidance",
        "tax treaty",
    ]
    standard_terms = ["esrs", "csrd", "eu taxonomy", "oecd", "ifrs", "issb", "gri"]
    threshold_terms = ["threshold", "limit", "rate", "deadline", "filing", "penalty", "withholding", "tax rate", "materiality"]

    for block in doc_ir.get("blocks", []):
        text = block.get("text", "")
        for sentence in _split_sentences(text):
            lower = sentence.lower()
            claim_type = None
            if any(term in lower for term in regulatory_terms):
                claim_type = "Regulatory reference"
            elif any(term in lower for term in standard_terms):
                claim_type = "Standard requirement"
            elif re.search(r"\b\d+[\d.,]*\s?(%|percent|eur|usd|gbp|basis points|bp)\b", lower) and any(
                term in lower for term in threshold_terms
            ):
                claim_type = "Threshold/requirement"

            if not claim_type:
                continue

            normalized = re.sub(r"\s+", " ", sentence).strip()
            if normalized in seen:
                continue
            seen.add(normalized)
            claims.append(
                {
                    "id": _new_id("claim"),
                    "type": claim_type,
                    "text": normalized,
                    "location": block.get("location", {}),
                    "status": "pending",
                    "sources": [],
                }
            )
            if len(claims) >= limit:
                return claims
    return claims


def _build_query(claim: Dict[str, Any], domain_hint: str, jurisdiction_hints: List[str]) -> str:
    text = claim.get("text", "")
    jurisdiction = " ".join(jurisdiction_hints) if jurisdiction_hints else ""
    if claim.get("type") == "Regulatory reference":
        return f"{text} {domain_hint} {jurisdiction} site:eur-lex.europa.eu OR site:europa.eu OR site:belastingdienst.nl"
    if claim.get("type") == "Standard requirement":
        return f"{text} {domain_hint} {jurisdiction} official guidance site:oecd.org OR site:ifrs.org"
    return f"{text} {domain_hint} {jurisdiction}"


def _is_blocked_source(url: str) -> bool:
    blocked = {
        "youtube.com",
        "youtu.be",
        "spotify.com",
        "tiktok.com",
        "instagram.com",
        "facebook.com",
        "reddit.com",
        "x.com",
        "twitter.com",
    }
    host = urlparse(url).netloc.lower()
    return any(host.endswith(domain) for domain in blocked)


def _is_primary_source(url: str) -> bool:
    allowed = {
        "eur-lex.europa.eu",
        "europa.eu",
        "oecd.org",
        "ifrs.org",
        "issb.org",
        "belastingdienst.nl",
        "rijksoverheid.nl",
        "gov.uk",
        ".gov",
    }
    host = urlparse(url).netloc.lower()
    return any(host.endswith(domain) for domain in allowed)


async def _verify_claims(
    claims: List[Dict[str, Any]],
    enable_web: bool,
    domain_hint: str,
    jurisdiction_hints: List[str],
) -> List[Dict[str, Any]]:
    if not enable_web:
        for claim in claims:
            claim["status"] = "skipped"
        return claims

    for claim in claims:
        query = _build_query(claim, domain_hint, jurisdiction_hints)
        try:
            result = await web_search(query=query, num_results=3, fetch_content=False)
        except Exception as exc:  # noqa: BLE001
            logger.error("Reviewer web search failed: %s", exc)
            claim["status"] = "error"
            continue

        results = result.get("results") or []
        filtered = [item for item in results if item.get("url") and not _is_blocked_source(item["url"])]
        primary = [item for item in filtered if item.get("url") and _is_primary_source(item["url"])]
        selected = primary or filtered

        if selected:
            claim["status"] = "verified" if primary else "verified_secondary"
            claim["sources"] = [
                {
                    "title": item.get("title"),
                    "url": item.get("url"),
                    "snippet": item.get("snippet") or "",
                }
                for item in selected
            ]
        elif results:
            claim["status"] = "weak_sources"
            claim["sources"] = [
                {
                    "title": item.get("title"),
                    "url": item.get("url"),
                    "snippet": item.get("snippet") or "",
                }
                for item in results
            ]
        else:
            claim["status"] = "not_found"
    return claims


def _format_location(location: Optional[Dict[str, Any]]) -> str:
    if not location:
        return "Not provided"
    parts = []
    for key in ("page", "slide", "paragraph", "section"):
        value = location.get(key)
        if value is not None:
            parts.append(f"{key}: {value}")
    return ", ".join(parts) or "Not provided"


def _build_review_pack_markdown(review: Dict[str, Any]) -> str:
    document = review.get("document", {})
    doc_name = document.get("file_name") or "Document"
    domains = review.get("domains") or ["General"]
    findings = review.get("findings") or []
    claims = review.get("claims") or []
    generated_at = datetime.utcnow().strftime("%Y-%m-%d")

    def _by_category(name: str) -> List[Dict[str, Any]]:
        return [f for f in findings if f.get("category") == name]

    def _render_findings(section_findings: List[Dict[str, Any]]) -> List[str]:
        if not section_findings:
            return ["- No findings flagged."]
        output = []
        for finding in section_findings:
            title = finding.get("title") or "Finding"
            description = finding.get("description") or ""
            recommendation = finding.get("recommended_fix") or "No recommendation provided."
            location = _format_location(finding.get("location"))
            severity = finding.get("severity") or "medium"
            needs_sme = "Yes" if finding.get("needs_human_judgment") else "No"
            output.append(f"- **{title}** ({severity})")
            output.append(f"  - Location: {location}")
            if description:
                output.append(f"  - Why it matters: {description}")
            output.append(f"  - Recommendation: {recommendation}")
            output.append(f"  - SME required: {needs_sme}")
        return output

    lines = [
        "# Review Pack",
        "",
        "## Overview",
        f"- Document: {doc_name}",
        f"- Generated: {generated_at}",
        f"- Domains: {', '.join(domains)}",
        f"- Findings: {len(findings)}",
        f"- Claims reviewed: {len(claims)}",
        "",
        "## Partner Quick Scan",
    ]

    lines.extend(_render_findings(_by_category("partner_scan")))
    lines.extend(["", "### Approval Gate", "- Approve", "- Approve with edits", "- Return for rework", "- Escalate to specialist"])
    lines.extend(["", "## Technical Substance Pack"])
    lines.extend(_render_findings(_by_category("technical")))
    lines.extend(["", "## Evidence & Citations Pack"])
    lines.extend(_render_findings(_by_category("evidence")))

    if not claims:
        lines.append("- No claims were extracted for verification.")
    else:
        lines.append("")
        lines.append("### Claims Ledger")
        for claim in claims:
            claim_type = claim.get("type") or "Claim"
            status = claim.get("status") or "pending"
            text = claim.get("text") or ""
            location = _format_location(claim.get("location"))
            lines.append(f"- **{claim_type}** ({status})")
            if text:
                lines.append(f"  - Claim: {text}")
            lines.append(f"  - Location: {location}")
            sources = claim.get("sources") or []
            if sources:
                lines.append("  - Sources:")
                for source in sources:
                    title = source.get("title") or "Source"
                    url = source.get("url") or ""
                    snippet = source.get("snippet") or ""
                    if url:
                        lines.append(f"    - {title} ({url})")
                    else:
                        lines.append(f"    - {title}")
                    if snippet:
                        lines.append(f"      - {snippet}")
            else:
                lines.append("  - Sources: none captured.")

    lines.extend(["", "## Risk, Disclaimers, and Governance Pack"])
    lines.extend(_render_findings(_by_category("risk")))
    lines.extend(["", "## Client-Readiness Pack"])
    lines.extend(_render_findings(_by_category("readiness")))
    lines.extend(["", "## Quality & Presentation Pack"])
    quality_findings = _by_category("quality") + _by_category("structure") + _by_category("formatting")
    lines.extend(_render_findings(quality_findings))

    lines.extend(["", "## Severity Rubric"])
    lines.extend([
        "- Blocker: wrong conclusion, missing legal basis, major inconsistency, unsourced key claim, risky wording, broken numbers.",
        "- High: weak defensibility, missing counterargument, unclear scope/limitations, unclear next steps.",
        "- Medium: structure/polish issues that reduce credibility.",
        "- Low: formatting issues or minor nits.",
    ])

    lines.extend(["", "## Actionable Fixes"])
    actionable = [f for f in findings if f.get("recommended_fix")]
    if not actionable:
        lines.append("- No actionable fixes captured.")
    else:
        for finding in actionable:
            lines.append(f"- {finding.get('recommended_fix')}")

    lines.extend(["", "## Questions for the Client"])
    sme_findings = [f for f in findings if f.get("needs_human_judgment")]
    if not sme_findings:
        lines.append("- No SME questions flagged.")
    else:
        for finding in sme_findings:
            lines.append(f"- Clarify: {finding.get('title')}")

    return "\n".join(lines)


def _build_findings_export_markdown(review: Dict[str, Any]) -> str:
    document = review.get("document", {})
    doc_name = document.get("file_name") or "Document"
    findings = review.get("findings") or []
    claims = review.get("claims") or []
    generated_at = datetime.utcnow().strftime("%Y-%m-%d")

    prioritized = sorted(
        findings,
        key=lambda item: (
            {"high": 0, "medium": 1, "low": 2}.get(item.get("severity") or "medium", 1),
            item.get("category") or "",
            item.get("title") or "",
        ),
    )

    lines = [
        "# Findings and Evidence Pack",
        "",
        "## Overview",
        f"- Document: {doc_name}",
        f"- Generated: {generated_at}",
        f"- Findings: {len(findings)}",
        f"- Claims reviewed: {len(claims)}",
        "",
        "## Prioritized Findings",
    ]

    if not prioritized:
        lines.append("- No findings flagged.")
    else:
        for finding in prioritized:
            title = finding.get("title") or "Finding"
            severity = (finding.get("severity") or "medium").capitalize()
            category = finding.get("category") or "general"
            description = finding.get("description") or ""
            recommendation = finding.get("recommended_fix") or "No recommendation provided."
            location = _format_location(finding.get("location"))
            lines.append(f"- **{title}** ({severity}, {category})")
            lines.append(f"  - Location: {location}")
            if description:
                lines.append(f"  - Why it matters: {description}")
            lines.append(f"  - Recommendation: {recommendation}")

    lines.extend(["", "## Claims Ledger"])
    if not claims:
        lines.append("- No claims were extracted for verification.")
    else:
        for claim in claims:
            claim_type = claim.get("type") or "Claim"
            status = claim.get("status") or "pending"
            text = claim.get("text") or ""
            location = _format_location(claim.get("location"))
            lines.append(f"- **{claim_type}** ({status})")
            if text:
                lines.append(f"  - Claim: {text}")
            lines.append(f"  - Location: {location}")
            sources = claim.get("sources") or []
            if sources:
                for source in sources[:5]:
                    title = source.get("title") or "Source"
                    url = source.get("url") or ""
                    if url:
                        lines.append(f"  - Source: {title} ({url})")
                    else:
                        lines.append(f"  - Source: {title}")

    return "\n".join(lines)


def _build_comment_text(finding: Dict[str, Any]) -> List[str]:
    title = finding.get("title") or "Review comment"
    severity = (finding.get("severity") or "medium").upper()
    category = finding.get("category") or "general"
    description = finding.get("description") or ""
    recommendation = finding.get("recommended_fix") or ""
    proposed_text = finding.get("proposed_text") or ""
    location = _format_location(finding.get("location"))
    lines = [
        f"{title} ({severity})",
        f"Category: {category}",
        f"Location: {location}",
    ]
    if description:
        lines.append(f"Issue: {description}")
    if recommendation:
        lines.append(f"Proposed change: {recommendation}")
    if proposed_text:
        lines.append(f"Proposed rewrite: {_summarize(proposed_text, 220)}")
    return lines


def _ensure_comments_part(files: Dict[str, bytes]) -> etree._Element:
    comments_xml = files.get("word/comments.xml")
    if comments_xml:
        return etree.fromstring(comments_xml)
    root = etree.Element("{http://schemas.openxmlformats.org/wordprocessingml/2006/main}comments")
    return root


def _ensure_content_types(files: Dict[str, bytes]) -> None:
    ct_path = "[Content_Types].xml"
    if ct_path not in files:
        return
    ct_tree = etree.fromstring(files[ct_path])
    ns = {"ct": "http://schemas.openxmlformats.org/package/2006/content-types"}
    for override in ct_tree.findall("ct:Override", ns):
        if override.get("PartName") == "/word/comments.xml":
            files[ct_path] = etree.tostring(ct_tree, xml_declaration=True, encoding="UTF-8")
            return
    override = etree.SubElement(ct_tree, "{http://schemas.openxmlformats.org/package/2006/content-types}Override")
    override.set("PartName", "/word/comments.xml")
    override.set(
        "ContentType",
        "application/vnd.openxmlformats-officedocument.wordprocessingml.comments+xml",
    )
    files[ct_path] = etree.tostring(ct_tree, xml_declaration=True, encoding="UTF-8")


def _ensure_document_relationship(files: Dict[str, bytes]) -> None:
    rels_path = "word/_rels/document.xml.rels"
    if rels_path not in files:
        return
    rel_tree = etree.fromstring(files[rels_path])
    ns = "http://schemas.openxmlformats.org/package/2006/relationships"
    existing = rel_tree.findall(f"{{{ns}}}Relationship")
    for rel in existing:
        if rel.get("Type") == "http://schemas.openxmlformats.org/officeDocument/2006/relationships/comments":
            files[rels_path] = etree.tostring(rel_tree, xml_declaration=True, encoding="UTF-8")
            return
    max_id = 0
    for rel in existing:
        rel_id = rel.get("Id", "")
        if rel_id.startswith("rId"):
            try:
                max_id = max(max_id, int(rel_id[3:]))
            except ValueError:
                continue
    new_rel = etree.SubElement(rel_tree, f"{{{ns}}}Relationship")
    new_rel.set("Id", f"rId{max_id + 1}")
    new_rel.set("Type", "http://schemas.openxmlformats.org/officeDocument/2006/relationships/comments")
    new_rel.set("Target", "comments.xml")
    files[rels_path] = etree.tostring(rel_tree, xml_declaration=True, encoding="UTF-8")


def _ensure_track_revisions(files: Dict[str, bytes]) -> None:
    settings_path = "word/settings.xml"
    w_ns = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
    if settings_path in files:
        settings_tree = etree.fromstring(files[settings_path])
    else:
        settings_tree = etree.Element(f"{{{w_ns}}}settings")
    if settings_tree.find(f".//{{{w_ns}}}trackRevisions") is None:
        etree.SubElement(settings_tree, f"{{{w_ns}}}trackRevisions")
    files[settings_path] = etree.tostring(settings_tree, xml_declaration=True, encoding="UTF-8")


def _highlight_paragraph(paragraph: etree._Element) -> None:
    w_ns = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
    for run in paragraph.findall(f".//{{{w_ns}}}r"):
        rpr = run.find(f"{{{w_ns}}}rPr")
        if rpr is None:
            rpr = etree.Element(f"{{{w_ns}}}rPr")
            run.insert(0, rpr)
        highlight = rpr.find(f"{{{w_ns}}}highlight")
        if highlight is None:
            highlight = etree.SubElement(rpr, f"{{{w_ns}}}highlight")
        highlight.set(f"{{{w_ns}}}val", "yellow")


def _apply_comment_to_paragraph(paragraph: etree._Element, comment_id: int) -> None:
    w_ns = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
    start = etree.Element(f"{{{w_ns}}}commentRangeStart")
    start.set(f"{{{w_ns}}}id", str(comment_id))
    end = etree.Element(f"{{{w_ns}}}commentRangeEnd")
    end.set(f"{{{w_ns}}}id", str(comment_id))
    ref_run = etree.Element(f"{{{w_ns}}}r")
    ref = etree.SubElement(ref_run, f"{{{w_ns}}}commentReference")
    ref.set(f"{{{w_ns}}}id", str(comment_id))

    children = list(paragraph)
    insert_at = 0
    if children and children[0].tag == f"{{{w_ns}}}pPr":
        insert_at = 1
    paragraph.insert(insert_at, start)
    paragraph.append(end)
    paragraph.append(ref_run)


def _add_comment_entry(comments_root: etree._Element, comment_id: int, finding: Dict[str, Any]) -> None:
    w_ns = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
    comment = etree.SubElement(comments_root, f"{{{w_ns}}}comment")
    comment.set(f"{{{w_ns}}}id", str(comment_id))
    comment.set(f"{{{w_ns}}}author", "Reviewer Agent")
    comment.set(f"{{{w_ns}}}date", datetime.utcnow().isoformat() + "Z")
    comment.set(f"{{{w_ns}}}initials", "RA")
    paragraph = etree.SubElement(comment, f"{{{w_ns}}}p")
    lines = _build_comment_text(finding)
    for index, line in enumerate(lines):
        run = etree.SubElement(paragraph, f"{{{w_ns}}}r")
        text = etree.SubElement(run, f"{{{w_ns}}}t")
        text.text = line
        if index < len(lines) - 1:
            br_run = etree.SubElement(paragraph, f"{{{w_ns}}}r")
            etree.SubElement(br_run, f"{{{w_ns}}}br")


def _add_text_run(parent: etree._Element, text: str, *, del_text: bool = False) -> None:
    w_ns = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
    run = etree.SubElement(parent, f"{{{w_ns}}}r")
    tag = "delText" if del_text else "t"
    node = etree.SubElement(run, f"{{{w_ns}}}{tag}")
    if text.strip() != text:
        node.set("{http://www.w3.org/XML/1998/namespace}space", "preserve")
    node.text = text


def _replace_paragraph_with_tracked_change(paragraph: etree._Element, new_text: str, change_id: int) -> None:
    if not new_text:
        return
    w_ns = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
    old_text = "".join(paragraph.itertext())
    children = list(paragraph)
    for child in children:
        if child.tag != f"{{{w_ns}}}pPr":
            paragraph.remove(child)
    if old_text:
        delete = etree.SubElement(paragraph, f"{{{w_ns}}}del")
        delete.set(f"{{{w_ns}}}id", str(change_id))
        delete.set(f"{{{w_ns}}}author", "Reviewer Agent")
        delete.set(f"{{{w_ns}}}date", datetime.utcnow().isoformat() + "Z")
        _add_text_run(delete, old_text, del_text=True)
    insert = etree.SubElement(paragraph, f"{{{w_ns}}}ins")
    insert.set(f"{{{w_ns}}}id", str(change_id))
    insert.set(f"{{{w_ns}}}author", "Reviewer Agent")
    insert.set(f"{{{w_ns}}}date", datetime.utcnow().isoformat() + "Z")
    for index, line in enumerate(new_text.splitlines()):
        if index > 0:
            run = etree.SubElement(insert, f"{{{w_ns}}}r")
            etree.SubElement(run, f"{{{w_ns}}}br")
        _add_text_run(insert, line)


def _insert_tracked_paragraph_after(paragraph: etree._Element, new_text: str, change_id: int) -> Optional[etree._Element]:
    if not new_text:
        return None
    w_ns = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
    parent = paragraph.getparent()
    if parent is None:
        return None
    new_para = etree.Element(f"{{{w_ns}}}p")
    insert = etree.SubElement(new_para, f"{{{w_ns}}}ins")
    insert.set(f"{{{w_ns}}}id", str(change_id))
    insert.set(f"{{{w_ns}}}author", "Reviewer Agent")
    insert.set(f"{{{w_ns}}}date", datetime.utcnow().isoformat() + "Z")
    for index, line in enumerate(new_text.splitlines()):
        if index > 0:
            run = etree.SubElement(insert, f"{{{w_ns}}}r")
            etree.SubElement(run, f"{{{w_ns}}}br")
        _add_text_run(insert, line)
    index = parent.index(paragraph)
    parent.insert(index + 1, new_para)
    return new_para


def _make_paragraph(text: str) -> etree._Element:
    w_ns = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
    paragraph = etree.Element(f"{{{w_ns}}}p")
    run = etree.SubElement(paragraph, f"{{{w_ns}}}r")
    node = etree.SubElement(run, f"{{{w_ns}}}t")
    node.text = text
    return paragraph


def _annotate_docx_bytes(
    doc_bytes: bytes,
    findings: List[Dict[str, Any]],
    *,
    prefer_locations: bool = True,
) -> io.BytesIO:
    if not findings:
        return io.BytesIO(doc_bytes)

    with zipfile.ZipFile(io.BytesIO(doc_bytes), "r") as zin:
        files = {name: zin.read(name) for name in zin.namelist()}

    if "word/document.xml" not in files:
        return io.BytesIO(doc_bytes)

    doc_tree = etree.fromstring(files["word/document.xml"])
    comments_root = _ensure_comments_part(files)
    _ensure_content_types(files)
    _ensure_document_relationship(files)
    _ensure_track_revisions(files)

    w_ns = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
    body = doc_tree.find(f".//{{{w_ns}}}body")
    paragraphs = doc_tree.findall(f".//{{{w_ns}}}p")
    max_comment_id = 0
    for comment in comments_root.findall(f".//{{{w_ns}}}comment"):
        try:
            max_comment_id = max(max_comment_id, int(comment.get(f"{{{w_ns}}}id", "0")))
        except ValueError:
            continue

    annotated = 0
    for finding in findings:
        target_paragraph = None
        location = finding.get("location") or {}
        if prefer_locations and location.get("paragraph"):
            try:
                idx = int(location.get("paragraph")) - 1
                if 0 <= idx < len(paragraphs):
                    target_paragraph = paragraphs[idx]
            except (TypeError, ValueError):
                target_paragraph = None
        if target_paragraph is None:
            title = finding.get("title") or ""
            if title:
                for paragraph in paragraphs:
                    text = "".join(paragraph.itertext())
                    if title in text:
                        target_paragraph = paragraph
                        break
        if target_paragraph is None and body is not None:
            note_text = f"Review note: {finding.get('title') or 'Missing element'}"
            target_paragraph = _make_paragraph(note_text)
            body.append(target_paragraph)
            paragraphs.append(target_paragraph)

        if target_paragraph is None:
            continue

        max_comment_id += 1
        _add_comment_entry(comments_root, max_comment_id, finding)
        proposed_text = (finding.get("proposed_text") or "").strip()
        change_type = (finding.get("change_type") or "replace").strip().lower()
        if proposed_text:
            if change_type == "insert_after":
                inserted = _insert_tracked_paragraph_after(target_paragraph, proposed_text, max_comment_id)
                if inserted is not None:
                    _highlight_paragraph(inserted)
            else:
                _replace_paragraph_with_tracked_change(target_paragraph, proposed_text, max_comment_id)
        elif finding.get("recommended_fix"):
            inserted = _insert_tracked_paragraph_after(
                target_paragraph, str(finding.get("recommended_fix")), max_comment_id
            )
            if inserted is not None:
                _highlight_paragraph(inserted)
        _apply_comment_to_paragraph(target_paragraph, max_comment_id)
        _highlight_paragraph(target_paragraph)
        annotated += 1
        if annotated >= 80:
            break

    files["word/document.xml"] = etree.tostring(doc_tree, xml_declaration=True, encoding="UTF-8")
    files["word/comments.xml"] = etree.tostring(comments_root, xml_declaration=True, encoding="UTF-8")

    output = io.BytesIO()
    with zipfile.ZipFile(output, "w", zipfile.ZIP_DEFLATED) as zout:
        for name, data in files.items():
            zout.writestr(name, data)
    output.seek(0)
    return output


def _annotate_review_pack_docx(buffer: io.BytesIO, findings: List[Dict[str, Any]]) -> io.BytesIO:
    buffer.seek(0)
    doc_bytes = buffer.read()
    return _annotate_docx_bytes(doc_bytes, findings, prefer_locations=False)


def _get_block_by_location(doc_ir: Dict[str, Any], location: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    if not location:
        return None
    for block in doc_ir.get("blocks", []):
        block_location = block.get("location") or {}
        if location.get("page") and block_location.get("page") == location.get("page"):
            if location.get("paragraph") and block_location.get("paragraph") != location.get("paragraph"):
                continue
            return block
        if location.get("slide") and block_location.get("slide") == location.get("slide"):
            return block
    return None


def _add_pdf_annotation(page, annotation: DictionaryObject) -> None:
    annots = page.get("/Annots")
    if annots is None:
        annots = ArrayObject()
        page[NameObject("/Annots")] = annots
    annots.append(annotation)


def _pdf_highlight_annotation(rect: List[float], contents: str) -> DictionaryObject:
    x0, y0, x1, y1 = rect
    quad = ArrayObject(
        [
            FloatObject(x0),
            FloatObject(y1),
            FloatObject(x1),
            FloatObject(y1),
            FloatObject(x0),
            FloatObject(y0),
            FloatObject(x1),
            FloatObject(y0),
        ]
    )
    return DictionaryObject(
        {
            NameObject("/Type"): NameObject("/Annot"),
            NameObject("/Subtype"): NameObject("/Highlight"),
            NameObject("/Rect"): ArrayObject(
                [FloatObject(x0), FloatObject(y0), FloatObject(x1), FloatObject(y1)]
            ),
            NameObject("/QuadPoints"): quad,
            NameObject("/Contents"): TextStringObject(contents),
            NameObject("/C"): ArrayObject([FloatObject(1.0), FloatObject(1.0), FloatObject(0.0)]),
            NameObject("/T"): TextStringObject("Reviewer Agent"),
        }
    )


def _pdf_text_annotation(x: float, y: float, contents: str) -> DictionaryObject:
    rect = ArrayObject([FloatObject(x), FloatObject(y), FloatObject(x + 20), FloatObject(y + 20)])
    return DictionaryObject(
        {
            NameObject("/Type"): NameObject("/Annot"),
            NameObject("/Subtype"): NameObject("/Text"),
            NameObject("/Rect"): rect,
            NameObject("/Contents"): TextStringObject(contents),
            NameObject("/C"): ArrayObject([FloatObject(1.0), FloatObject(1.0), FloatObject(0.0)]),
            NameObject("/T"): TextStringObject("Reviewer Agent"),
        }
    )


def _find_pdf_word_bbox(words: List[Dict[str, Any]], token: str) -> Optional[Dict[str, float]]:
    if not token:
        return None
    needle = token.lower()
    for word in words:
        text = str(word.get("text") or "").lower()
        if text == needle or text.startswith(needle):
            return {
                "x0": float(word.get("x0", 0)),
                "x1": float(word.get("x1", 0)),
                "top": float(word.get("top", 0)),
                "bottom": float(word.get("bottom", 0)),
            }
    return None


def _annotate_pdf_bytes(
    doc_bytes: bytes,
    findings: List[Dict[str, Any]],
    doc_ir: Dict[str, Any],
) -> io.BytesIO:
    if not findings:
        return io.BytesIO(doc_bytes)

    reader = PdfReader(io.BytesIO(doc_bytes))
    writer = PdfWriter()

    with pdfplumber.open(io.BytesIO(doc_bytes)) as pdf:
        for page_index, page in enumerate(reader.pages):
            page_number = page_index + 1
            page_findings = [f for f in findings if (f.get("location") or {}).get("page") == page_number]
            if not page_findings:
                writer.add_page(page)
                continue

            words = []
            try:
                words = pdf.pages[page_index].extract_words() or []
            except Exception:
                words = []

            page_height = float(page.mediabox.height)
            for finding in page_findings:
                block = _get_block_by_location(doc_ir, finding.get("location") or {})
                text = block.get("text") if block else ""
                token = re.findall(r"[A-Za-z0-9%]+", text or "")
                token = token[0] if token else ""
                bbox = _find_pdf_word_bbox(words, token)
                comment_text = "\n".join(_build_comment_text(finding))
                if bbox:
                    x0, x1 = bbox["x0"], bbox["x1"]
                    y0 = page_height - bbox["bottom"]
                    y1 = page_height - bbox["top"]
                    rect = [x0, y0, x1, y1]
                    annot = _pdf_highlight_annotation(rect, comment_text)
                    _add_pdf_annotation(page, annot)
                else:
                    annot = _pdf_text_annotation(20, page_height - 40, comment_text)
                    _add_pdf_annotation(page, annot)

            writer.add_page(page)

    output = io.BytesIO()
    writer.write(output)
    output.seek(0)
    return output


def _highlight_pptx_shape(slide, shape) -> None:
    highlight = slide.shapes.add_shape(
        MSO_AUTO_SHAPE_TYPE.RECTANGLE,
        shape.left,
        shape.top,
        shape.width,
        shape.height,
    )
    highlight.fill.solid()
    highlight.fill.fore_color.rgb = RGBColor(255, 255, 0)
    highlight.fill.transparency = 0.4
    highlight.line.fill.background()
    shape.element.addprevious(highlight.element)


def _add_pptx_comment_box(slide, text: str, index: int, slide_width) -> None:
    box_width = Inches(3.0)
    box_height = Inches(1.1)
    left = slide_width - box_width - Inches(0.3)
    top = Inches(0.3 + index * 1.2)
    box = slide.shapes.add_shape(
        MSO_AUTO_SHAPE_TYPE.ROUNDED_RECTANGLE, left, top, box_width, box_height
    )
    box.fill.solid()
    box.fill.fore_color.rgb = RGBColor(255, 250, 205)
    box.line.color.rgb = RGBColor(200, 160, 0)
    text_frame = box.text_frame
    text_frame.text = text


def _annotate_pptx_bytes(
    doc_bytes: bytes,
    findings: List[Dict[str, Any]],
    doc_ir: Dict[str, Any],
) -> io.BytesIO:
    if not findings:
        return io.BytesIO(doc_bytes)

    prs = Presentation(io.BytesIO(doc_bytes))
    slide_width = prs.slide_width

    for index, slide in enumerate(prs.slides):
        slide_number = index + 1
        slide_findings = [f for f in findings if (f.get("location") or {}).get("slide") == slide_number]
        if not slide_findings:
            continue

        highlight_targets = []
        for finding in slide_findings:
            block = _get_block_by_location(doc_ir, finding.get("location") or {})
            if not block:
                continue
            tokens = re.findall(r"[A-Za-z0-9%]+", block.get("text") or "")[:3]
            if not tokens:
                continue
            highlight_targets.append([t.lower() for t in tokens])

        for shape in slide.shapes:
            if not shape.has_text_frame:
                continue
            shape_text = shape.text.lower()
            if any(all(token in shape_text for token in tokens) for tokens in highlight_targets):
                _highlight_pptx_shape(slide, shape)
                break

        notes = slide.notes_slide.notes_text_frame
        if not notes.text.strip():
            notes.text = "Reviewer Agent comments:"
        for idx, finding in enumerate(slide_findings[:4]):
            comment_text = " | ".join(_build_comment_text(finding))
            notes.add_paragraph().text = comment_text
            _add_pptx_comment_box(slide, comment_text, idx, slide_width)

    output = io.BytesIO()
    prs.save(output)
    output.seek(0)
    return output


def _init_steps() -> List[Dict[str, Any]]:
    return [
        {"id": step["id"], "label": step["label"], "status": "pending", "progress": 0}
        for step in STEP_CATALOG
    ]


def _update_step(steps: List[Dict[str, Any]], step_id: str, **updates: Any) -> Dict[str, Any]:
    for step in steps:
        if step["id"] == step_id:
            step.update(updates)
            return step
    return {}


@router.post("/reviewer/upload")
async def reviewer_upload(file: UploadFile = File(...)) -> Dict[str, Any]:
    if not file.filename:
        raise HTTPException(status_code=400, detail="Missing filename.")
    ext = Path(file.filename).suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(status_code=400, detail="Unsupported file type.")

    doc_id = _new_id("doc")
    filename = _safe_filename(file.filename)
    dest = UPLOAD_DIR / f"{doc_id}_{filename}"

    await _save_upload(file, dest)

    doc = {
        "id": doc_id,
        "name": filename,
        "path": str(dest),
        "metadata": {
            "uploaded_at": datetime.utcnow().isoformat() + "Z",
            "size_bytes": dest.stat().st_size,
        },
    }
    DOCUMENT_STORE[doc_id] = doc
    _persist_document_state(doc)
    return {"doc_id": doc_id, "file_name": filename, "metadata": doc["metadata"]}


@router.post("/reviewer/reviews")
async def reviewer_start(payload: Dict[str, Any]) -> Dict[str, Any]:
    doc_id = payload.get("doc_id")
    document = _load_document_state(doc_id) if doc_id else None
    if not doc_id or not document:
        raise HTTPException(status_code=404, detail="Document not found.")

    review_id = _new_id("review")
    review = {
        "id": review_id,
        "doc_id": doc_id,
        "status": "queued",
        "created_at": datetime.utcnow().isoformat() + "Z",
        "steps": _init_steps(),
        "findings": [],
        "claims": [],
        "events": [],
        "options": {
            "enable_web_verification": bool(payload.get("enable_web_verification")),
        },
    }
    REVIEW_STORE[review_id] = review
    _persist_review_state(review)
    return {"review_id": review_id, "status": review["status"]}


@router.get("/reviewer/reviews/{review_id}")
async def reviewer_status(review_id: str) -> Dict[str, Any]:
    review = _load_review_state(review_id)
    if not review:
        raise HTTPException(status_code=404, detail="Review not found.")
    return {
        "review_id": review_id,
        "status": review["status"],
        "steps": review["steps"],
        "findings": review["findings"],
        "claims": review["claims"],
    }


@router.get("/reviewer/reviews/{review_id}/findings")
async def reviewer_findings(
    review_id: str,
    request: Request,
    client_name: str = "Company Client",
    consultant_name: str = "Reviewer Agent",
    subject: Optional[str] = None,
    format: Optional[str] = None,
):
    review = _load_review_state(review_id)
    if not review:
        raise HTTPException(status_code=404, detail="Review not found.")

    wants_json = (format or "").lower() == "json" or "application/json" in (
        request.headers.get("accept", "").lower()
    )
    if wants_json:
        return {
            "review_id": review_id,
            "status": review["status"],
            "findings": review.get("findings", []),
            "claims": review.get("claims", []),
        }

    document = review.get("document", {})
    doc_name = document.get("file_name") or "Findings"
    subject_line = subject or f"Findings and Evidence - {doc_name}"
    markdown_body = _build_findings_export_markdown(review)
    header_fields = {
        "to": client_name,
        "from": consultant_name,
        "date": datetime.utcnow().strftime("%Y-%m-%d"),
        "subject": subject_line,
    }
    buffer = markdown_to_docx(
        markdown_body,
        title="Findings and Evidence Pack",
        header_fields=header_fields,
        include_title=True,
        template_path=_get_review_template_path(),
    )

    filename = f"Findings_Evidence_{review_id}.docx"
    headers = {"Content-Disposition": f'attachment; filename="{filename}"'}
    return StreamingResponse(
        buffer,
        media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        headers=headers,
    )


@router.get("/reviewer/reviews/{review_id}/events")
async def reviewer_events(review_id: str, request: Request) -> EventSourceResponse:
    review = _load_review_state(review_id)
    if not review:
        raise HTTPException(status_code=404, detail="Review not found.")

    async def _run_pipeline() -> AsyncGenerator[Dict[str, Any], None]:
        review["status"] = "running"
        _persist_review_state(review)
        doc = _load_document_state(review["doc_id"])
        if not doc:
            raise HTTPException(status_code=404, detail="Document not found.")

        yield _event("status", {"stage": "parse", "message": "Parsing document and building canonical IR."})
        step = _update_step(review["steps"], "parse", status="running", progress=10)
        yield _event("step", step)

        doc_ir = _build_document_ir(doc)
        ir_path = _persist_ir(doc["id"], doc_ir)
        review["ir_path"] = ir_path
        review["document"] = {
            "doc_id": doc_ir["doc_id"],
            "file_name": doc_ir["file_name"],
            "summary": doc_ir["summary"],
            "structure": doc_ir["structure"],
            "doc_path": doc["path"],
        }
        _persist_review_state(review)
        step = _update_step(
            review["steps"],
            "parse",
            status="completed",
            progress=100,
            detail=f'{doc_ir["summary"]["block_count"]} blocks, {doc_ir["summary"]["structure_count"]} sections',
        )
        yield _event("document", review["document"])
        yield _event("step", step)

        if await request.is_disconnected():
            return

        domains = _classify_domains(doc_ir["blocks"])
        review["domains"] = domains
        doc_text = _collect_text(doc_ir["blocks"])
        jurisdiction_hints = _detect_jurisdictions(doc_text)
        review["jurisdictions"] = jurisdiction_hints
        yield _event("routing", {"domains": domains, "jurisdictions": jurisdiction_hints})

        yield _event("status", {"stage": "partner_scan", "message": "Running partner quick scan."})
        step = _update_step(review["steps"], "partner_scan", status="running", progress=25)
        yield _event("step", step)
        partner_findings = _run_partner_quick_scan(doc_ir)
        review["findings"].extend(partner_findings)
        _persist_review_state(review)
        for finding in partner_findings:
            yield _event("finding", finding)
        step = _update_step(
            review["steps"],
            "partner_scan",
            status="completed",
            progress=100,
            detail=f"{len(partner_findings)} findings",
        )
        yield _event("step", step)

        if await request.is_disconnected():
            return

        yield _event("status", {"stage": "technical", "message": "Checking technical substance and logic chain."})
        step = _update_step(review["steps"], "technical", status="running", progress=40)
        yield _event("step", step)
        technical_findings = _run_technical_substance(doc_ir)
        review["findings"].extend(technical_findings)
        _persist_review_state(review)
        for finding in technical_findings:
            yield _event("finding", finding)
        step = _update_step(
            review["steps"],
            "technical",
            status="completed",
            progress=100,
            detail=f"{len(technical_findings)} findings",
        )
        yield _event("step", step)

        if await request.is_disconnected():
            return

        yield _event("status", {"stage": "evidence", "message": "Extracting claims and citation coverage."})
        step = _update_step(review["steps"], "evidence", status="running", progress=55)
        yield _event("step", step)
        claims = _extract_claims(doc_ir)
        review["claims"] = claims
        _persist_review_state(review)
        for claim in claims:
            yield _event("claim", claim)
        evidence_findings = _run_evidence_pack(doc_ir, claims)
        review["findings"].extend(evidence_findings)
        _persist_review_state(review)
        for finding in evidence_findings:
            yield _event("finding", finding)
        step = _update_step(
            review["steps"],
            "evidence",
            status="completed",
            progress=100,
            detail=f"{len(claims)} claims",
        )
        yield _event("step", step)

        if await request.is_disconnected():
            return

        verify_message = (
            "Verifying claims against trusted sources."
            if review["options"]["enable_web_verification"]
            else "Web verification disabled; marking claims as skipped."
        )
        yield _event("status", {"stage": "verify", "message": verify_message})
        step = _update_step(review["steps"], "verify", status="running", progress=70)
        yield _event("step", step)
        domain_hint = domains[0] if domains else "General"
        verified_claims = await _verify_claims(
            review["claims"],
            review["options"]["enable_web_verification"],
            domain_hint,
            jurisdiction_hints,
        )
        review["claims"] = verified_claims
        _persist_review_state(review)
        for claim in verified_claims:
            yield _event("claim", claim)
        status_counts: Dict[str, int] = {}
        for claim in verified_claims:
            status = claim.get("status", "unknown")
            status_counts[status] = status_counts.get(status, 0) + 1
        verified_total = status_counts.get("verified", 0) + status_counts.get("verified_secondary", 0)
        step = _update_step(
            review["steps"],
            "verify",
            status="completed",
            progress=100,
            detail=f"{verified_total} verified, {status_counts.get('not_found', 0)} not found, {status_counts.get('skipped', 0)} skipped",
        )
        yield _event("step", step)

        if await request.is_disconnected():
            return

        yield _event("status", {"stage": "risk", "message": "Checking limitations, disclaimers, and governance."})
        step = _update_step(review["steps"], "risk", status="running", progress=80)
        yield _event("step", step)
        risk_findings = _run_risk_governance(doc_ir)
        review["findings"].extend(risk_findings)
        _persist_review_state(review)
        for finding in risk_findings:
            yield _event("finding", finding)
        step = _update_step(
            review["steps"],
            "risk",
            status="completed",
            progress=100,
            detail=f"{len(risk_findings)} findings",
        )
        yield _event("step", step)

        if await request.is_disconnected():
            return

        yield _event("status", {"stage": "readiness", "message": "Assessing client readiness and next steps."})
        step = _update_step(review["steps"], "readiness", status="running", progress=88)
        yield _event("step", step)
        readiness_findings = _run_client_readiness(doc_ir)
        review["findings"].extend(readiness_findings)
        _persist_review_state(review)
        for finding in readiness_findings:
            yield _event("finding", finding)
        step = _update_step(
            review["steps"],
            "readiness",
            status="completed",
            progress=100,
            detail=f"{len(readiness_findings)} findings",
        )
        yield _event("step", step)

        if await request.is_disconnected():
            return

        yield _event("status", {"stage": "quality", "message": "Reviewing structure, tone, and presentation quality."})
        step = _update_step(review["steps"], "quality", status="running", progress=5)
        yield _event("step", step)
        quality_findings = _run_quality_presentation(doc_ir)
        review["findings"].extend(quality_findings)
        _persist_review_state(review)
        for finding in quality_findings:
            yield _event("finding", finding)

        blocks = doc_ir.get("blocks", [])
        section_titles = {
            section.get("id"): section.get("title", "")
            for section in doc_ir.get("structure", [])
            if section.get("id")
        }
        doc_type = _detect_doc_type(doc_text, doc_ir.get("file_type", ""))
        chunks = _chunk_blocks(blocks, 3)
        total_chunks = len(chunks)
        if total_chunks:
            yield _event(
                "status",
                {
                    "stage": "quality",
                    "message": f"Running LLM critical review across all blocks (0/{total_chunks}).",
                },
            )
            for index, chunk in enumerate(chunks, start=1):
                llm_block_findings = await asyncio.to_thread(
                    _llm_review_chunk,
                    chunk,
                    file_type=doc_ir.get("file_type", ""),
                    doc_type=doc_type,
                    domains=domains,
                    jurisdictions=jurisdiction_hints,
                    section_titles=section_titles,
                )
                review["findings"].extend(llm_block_findings)
                _persist_review_state(review)
                for finding in llm_block_findings:
                    yield _event("finding", finding)
                progress = min(98, int(index / total_chunks * 90) + 5)
                step = _update_step(
                    review["steps"],
                    "quality",
                    status="running",
                    progress=progress,
                    detail=f"LLM reviewed {index}/{total_chunks} chunks",
                )
                yield _event("step", step)
                if index % 3 == 0 or index == total_chunks:
                    yield _event(
                        "status",
                        {
                            "stage": "quality",
                            "message": f"LLM critical review {index}/{total_chunks} chunks.",
                        },
                    )
                if await request.is_disconnected():
                    return
        else:
            yield _event("status", {"stage": "quality", "message": "No blocks found for LLM review."})

        yield _event("status", {"stage": "quality", "message": "Running LLM gap analysis for missing items."})
        llm_findings = await asyncio.to_thread(_llm_gap_analysis, doc_ir, domains, jurisdiction_hints)
        review["findings"].extend(llm_findings)
        _persist_review_state(review)
        for finding in llm_findings:
            yield _event("finding", finding)
        step = _update_step(
            review["steps"],
            "quality",
            status="completed",
            progress=100,
            detail=f"{_count_findings(review['findings'], 'quality')} findings",
        )
        yield _event("step", step)

        for step_id, category in [
            ("partner_scan", "partner_scan"),
            ("technical", "technical"),
            ("evidence", "evidence"),
            ("risk", "risk"),
            ("readiness", "readiness"),
        ]:
            count = _count_findings(review["findings"], category)
            detail = f"{count} findings"
            if step_id == "evidence":
                detail = f"{count} findings, {len(review['claims'])} claims"
            step = _update_step(review["steps"], step_id, detail=detail)
            yield _event("step", step)

        review["status"] = "completed"
        _persist_review_state(review)
        step = _update_step(review["steps"], "pack", status="completed", progress=100)
        yield _event("step", step)
        yield _event(
            "done",
            {
                "review_id": review_id,
                "status": review["status"],
                "findings_count": len(review["findings"]),
                "claims_count": len(review["claims"]),
            },
        )

    async def event_generator() -> AsyncGenerator[Dict[str, Any], None]:
        for event in review.get("events", []):
            yield event
        async for event in _run_pipeline():
            review["events"].append(event)
            yield event

    # Send keep-alive pings to prevent App Service idle timeouts on SSE.
    return EventSourceResponse(event_generator(), media_type="text/event-stream", ping=15)


@router.get("/reviewer/reviews/{review_id}/pack")
async def reviewer_pack(
    review_id: str,
    client_name: str = "Company Client",
    consultant_name: str = "Reviewer Agent",
    subject: Optional[str] = None,
) -> StreamingResponse:
    review = _load_review_state(review_id)
    if not review:
        raise HTTPException(status_code=404, detail="Review not found.")

    document = review.get("document", {})
    doc_name = document.get("file_name") or "Review Pack"
    subject_line = subject or f"Review Pack - {doc_name}"

    doc_path = Path(review.get("document", {}).get("file_name") or "")
    source_path = Path(review.get("document", {}).get("doc_path") or "")
    doc_ir = {}
    if review.get("ir_path") and Path(review["ir_path"]).exists():
        try:
            doc_ir = json.loads(Path(review["ir_path"]).read_text(encoding="utf-8"))
        except Exception:
            doc_ir = {}
    if source_path.exists():
        suffix = source_path.suffix.lower()
        source_bytes = source_path.read_bytes()
        if suffix == ".docx":
            annotated = _annotate_docx_bytes(
                source_bytes, review.get("findings", []), prefer_locations=True
            )
            filename = f"{doc_path.stem or 'Reviewed'}-reviewed.docx"
            headers = {"Content-Disposition": f'attachment; filename="{filename}"'}
            return StreamingResponse(
                annotated,
                media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                headers=headers,
            )
        if suffix == ".pdf":
            annotated = _annotate_pdf_bytes(source_bytes, review.get("findings", []), doc_ir)
            filename = f"{doc_path.stem or 'Reviewed'}-reviewed.pdf"
            headers = {"Content-Disposition": f'attachment; filename="{filename}"'}
            return StreamingResponse(
                annotated,
                media_type="application/pdf",
                headers=headers,
            )
        if suffix == ".pptx":
            annotated = _annotate_pptx_bytes(source_bytes, review.get("findings", []), doc_ir)
            filename = f"{doc_path.stem or 'Reviewed'}-reviewed.pptx"
            headers = {"Content-Disposition": f'attachment; filename="{filename}"'}
            return StreamingResponse(
                annotated,
                media_type="application/vnd.openxmlformats-officedocument.presentationml.presentation",
                headers=headers,
            )

    markdown_body = _build_review_pack_markdown(review)
    header_fields = {
        "to": client_name,
        "from": consultant_name,
        "date": datetime.utcnow().strftime("%Y-%m-%d"),
        "subject": subject_line,
    }
    buffer = markdown_to_docx(
        markdown_body,
        title="Review Pack",
        header_fields=header_fields,
        include_title=True,
        template_path=_get_review_template_path(),
    )
    buffer = _annotate_review_pack_docx(buffer, review.get("findings", []))

    filename = f"Review_Pack_{review_id}.docx"
    headers = {"Content-Disposition": f'attachment; filename="{filename}"'}
    return StreamingResponse(
        buffer,
        media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        headers=headers,
    )
