"""
Word Document Generator (Template-aware)
Converts markdown-formatted tax memos to professionally formatted Word documents.

Key features:
- If a Tax Memo Template (.docx) is available, uses it as the base:
  - Replaces {{Client Name}}, {{Consultant Name}}, {{Current Date}}, {{Subject}} in the header table
  - Clears the sample body content
  - Inserts generated memo content with heading/list/table formatting

- If no template is found, falls back to creating a styled document from scratch.
"""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from io import BytesIO
from pathlib import Path
from typing import Optional, Dict, Tuple, List

from docx import Document
from docx.shared import Pt, RGBColor, Inches
from docx.enum.text import WD_ALIGN_PARAGRAPH


# -------------------------------------------------------------------------
# Monkey-patch python-docx bug where Sections negative indexing throws IndexError
# -------------------------------------------------------------------------
try:
    from docx.section import Sections
    _orig_getitem = Sections.__getitem__
    def _safe_getitem(self, key):
        if isinstance(key, int) and key < 0:
            key = len(self) + key
        return _orig_getitem(self, key)
    Sections.__getitem__ = _safe_getitem
except Exception:
    pass


# -----------------------------
# Paths (logo + docx template)
# -----------------------------

COMPANY_LOGO_PATHS = [
    Path(__file__).resolve().parents[4] / "frontend" / "logos" / "company-transparent.png",
    Path(__file__).resolve().parents[4] / "company logo.png",
]

TAX_MEMO_DOCX_TEMPLATE_PATHS = [
    # Preferred sub-package templates location
    Path(__file__).resolve().parents[1] / "templates" / "Tax Memo Template.docx",
    Path(__file__).resolve().parents[1] / "templates" / "tax_memo_template.docx",
    # Fallback to prompts folder
    Path(__file__).resolve().parents[1] / "prompts" / "Tax Memo Template.docx",
    Path(__file__).resolve().parents[1] / "prompts" / "tax_memo_template.docx",
    # Monorepo/Backend root-level fallback templates
    Path(__file__).resolve().parents[3] / "Tax_Memo_Test.docx",
    Path(__file__).resolve().parents[3] / "COMPANY ADVISORY - Tax Memo Template.docx",
    Path(__file__).resolve().parents[4] / "Tax_Memo_Test.docx",
    Path(__file__).resolve().parents[4] / "COMPANY ADVISORY - Tax Memo Template.docx",
]


def get_company_logo_path() -> Optional[Path]:
    """Get the Company logo path, trying multiple locations."""
    for path in COMPANY_LOGO_PATHS:
        if path.exists():
            return path
    return None


def get_tax_memo_template_path() -> Optional[Path]:
    """Locate a Word (.docx) template for tax memos, if present."""
    for path in TAX_MEMO_DOCX_TEMPLATE_PATHS:
        if path.exists():
            return path
    return None


# -----------------------------
# Public API
# -----------------------------

HEADER_LINE_RE = re.compile(r"^\*\*(To|From|Date|Subject|Tax reference)\*\*:\s*(.+)\s*$", re.IGNORECASE)
H1_RE = re.compile(r"^\#\s+(.+?)\s*$")

DOCX_SKILL_REQUIREMENTS = (
    "Follow the DOCX creation skill before shipping final Word files.",
    "Use a project-owned DOCX template and structured Word styles instead of treating markdown as the final artifact.",
    "Render generated documents to page images and check them before shipping.",
    "Inspect rendered pages for clipping, overlap, missing glyphs, broken tables, spacing drift, and header/footer issues.",
    "Keep comments/review notes separate from the clean final document text.",
    "Scrub private document metadata where possible before returning the file.",
)


@dataclass(frozen=True)
class DocxSkillValidationResult:
    status: str
    detail: str
    render_script: Optional[str] = None
    page_count: int = 0
    output_dir: Optional[str] = None


def get_docx_skill_requirements() -> List[str]:
    """Expose the backend's canonical DOCX skill contract for API/UI prompts."""
    return list(DOCX_SKILL_REQUIREMENTS)


def markdown_to_docx(
    markdown_text: str,
    title: str = "Tax Memo",
    *,
    template_path: Optional[Path] = None,
    header_fields: Optional[Dict[str, str]] = None,
    include_logo: Optional[bool] = None,
    include_title: Optional[bool] = None,
    clean_llm_output: bool = True,
    remove_disclaimer_sections: bool = False,
) -> BytesIO:
    """
    Convert markdown text to a Word document.

    If a docx template exists (or template_path is provided), it will:
    - load the template
    - fill the 4-row To/From/Date/Subject table placeholders
    - remove sample body content
    - insert rendered memo body

    Otherwise, it will create a new document and apply Company-ish styles.
    """
    if clean_llm_output:
        markdown_text = _clean_llm_output(markdown_text, remove_disclaimer_sections=remove_disclaimer_sections)

    # Discover template if not provided
    template_path = template_path or get_tax_memo_template_path()
    using_template = bool(template_path and Path(template_path).exists())

    if not using_template:
        raise FileNotFoundError(
            "Required project-owned DOCX template ('Tax Memo Template.docx') could not be resolved at any configured path. "
            "Please ensure that the template exists in 'backend/app/templates/Tax Memo Template.docx' or the repository root "
            "to support reliable document generation and avoid python-docx internal package errors."
        )

    # Default behaviour: if using template, don't add logo/title again
    if include_logo is None:
        include_logo = not using_template
    if include_title is None:
        include_title = not using_template

    # Extract header block from markdown if present
    extracted_header, markdown_body = _extract_header_block(markdown_text)

    merged_header = dict(extracted_header)
    if header_fields:
        merged_header.update({k: v for k, v in header_fields.items() if v is not None})

    # Strip leading H1 title from body if template already has title
    if using_template or not include_title:
        markdown_body = _strip_leading_h1(markdown_body, expected_title=title)

    # Always initialize Document with the project-owned template path to bypass missing python-docx default.docx bug
    doc = Document(str(template_path))

    if using_template:
        _fill_template_header_table(doc, merged_header)
        _clear_body_after_first_table(doc)  # removes sample content
    else:
        # Clear template body if we want a completely empty from-scratch document
        body = doc.element.body
        for child in list(body.iterchildren()):
            if child.tag.endswith("}sectPr"):
                continue
            body.remove(child)

        # Optional logo + title
        if include_logo:
            _add_logo(doc)

        if include_title:
            _add_title(doc, title)

    # Configure styles for all documents (template or not) to ensure black headings
    _configure_styles(doc)

    # If not using template, also render header table at top when header info exists
    if (not using_template) and merged_header:
        _add_header_table(doc, merged_header)

    # Render markdown body
    _render_markdown_to_doc(doc, markdown_body)

    _scrub_core_properties(doc, title=title)

    # Save to BytesIO
    buffer = BytesIO()
    doc.save(buffer)
    buffer.seek(0)
    return buffer


def validate_docx_with_skill(docx_buffer: BytesIO) -> DocxSkillValidationResult:
    """
    Run the DOCX skill render gate when the skill renderer exists.

    The interactive visual inspection required by the skill cannot be automated inside
    the API response path, but rendering with artifact-tool catches hard failures and
    produces the same page PNG artifacts that must be inspected in agent workflows.
    """
    renderer = _find_docx_skill_renderer()
    if renderer is None:
        return DocxSkillValidationResult(
            status="skipped",
            detail="DOCX skill renderer not found; generated document without render gate.",
        )

    timeout_seconds = int(os.getenv("DOCX_SKILL_RENDER_TIMEOUT", "120"))
    keep_artifacts = os.getenv("DOCX_SKILL_KEEP_RENDER_ARTIFACTS", "").lower() in {"1", "true", "yes"}

    if keep_artifacts:
        work_dir = Path(tempfile.mkdtemp(prefix="tax_memo_docx_skill_"))
        cleanup = False
    else:
        temp_context = tempfile.TemporaryDirectory(prefix="tax_memo_docx_skill_")
        work_dir = Path(temp_context.name)
        cleanup = True

    try:
        input_path = work_dir / "memo.docx"
        output_dir = work_dir / "rendered"
        output_dir.mkdir(parents=True, exist_ok=True)

        original_pos = docx_buffer.tell()
        docx_buffer.seek(0)
        input_path.write_bytes(docx_buffer.read())
        docx_buffer.seek(original_pos)

        cmd = [
            sys.executable,
            str(renderer),
            str(input_path),
            "--output_dir",
            str(output_dir),
            "--renderer",
            "artifact-tool",
        ]
        completed = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=timeout_seconds,
            check=False,
        )
        if completed.returncode != 0:
            stderr = (completed.stderr or completed.stdout or "").strip()
            return DocxSkillValidationResult(
                status="failed",
                detail=f"DOCX skill render failed: {stderr[:500] or 'renderer returned a non-zero exit code'}",
                render_script=str(renderer),
                output_dir=str(output_dir) if keep_artifacts else None,
            )

        page_images = sorted(output_dir.glob("page-*.png"))
        if not page_images:
            return DocxSkillValidationResult(
                status="failed",
                detail="DOCX skill render completed but produced no page PNGs.",
                render_script=str(renderer),
                output_dir=str(output_dir) if keep_artifacts else None,
            )

        return DocxSkillValidationResult(
            status="passed",
            detail=f"Rendered {len(page_images)} page PNG(s) with artifact-tool.",
            render_script=str(renderer),
            page_count=len(page_images),
            output_dir=str(output_dir) if keep_artifacts else None,
        )
    except subprocess.TimeoutExpired:
        return DocxSkillValidationResult(
            status="failed",
            detail=f"DOCX skill render timed out after {timeout_seconds} seconds.",
            render_script=str(renderer),
        )
    finally:
        if cleanup:
            temp_context.cleanup()


def _find_docx_skill_renderer() -> Optional[Path]:
    env_renderer = os.getenv("DOCX_SKILL_RENDERER")
    candidates: List[Path] = []
    if env_renderer:
        candidates.append(Path(env_renderer))


    for candidate in candidates:
        if candidate.exists():
            return candidate.resolve()
    return None


def _scrub_core_properties(doc: Document, *, title: str) -> None:
    """Remove user-specific document metadata from generated files."""
    try:
        props = doc.core_properties
        props.author = "Company"
        props.last_modified_by = "Company"
        props.comments = ""
        props.subject = title
        props.keywords = ""
        props.category = ""
    except Exception:
        pass


# -----------------------------
# Template helpers
# -----------------------------

def _fill_template_header_table(doc: Document, header: Dict[str, str]) -> None:
    """
    Fills placeholders in the template header table:

    Template placeholders:
    - {{Client Name}}
    - {{Consultant Name}}
    - {{Current Date}}
    - {{Subject}}

    These were observed in the shared template docx.
    """
    if not doc.tables:
        return

    # First table is assumed to be the 4-row To/From/Date/Subject table
    table = doc.tables[0]

    placeholder_map = {
        "{{Client Name}}": header.get("to") or header.get("client_name") or header.get("recipient") or "",
        "{{Consultant Name}}": header.get("from") or header.get("consultant_name") or header.get("preparer") or "",
        "{{Current Date}}": header.get("date") or header.get("current_date") or "",
        "{{Subject}}": header.get("subject") or header.get("re") or "",
    }

    for row in table.rows:
        for cell in row.cells:
            for p in cell.paragraphs:
                _replace_placeholders_in_paragraph(p, placeholder_map)


def _clear_body_after_first_table(doc: Document) -> None:
    """
    Removes all body content AFTER the first table.
    This wipes the template's sample memo text while preserving:
    - title paragraph(s)
    - the 4-row header table
    - headers/footers and styles (by preserving the sectPr tag)
    """
    body = doc.element.body
    children = list(body.iterchildren())

    found_first_tbl = False
    for child in children:
        # Never remove the section properties (sectPr) tag as it defines headers/footers/margins
        if child.tag.endswith("}sectPr"):
            continue
        # Once we hit the first table, everything after it is removed
        if not found_first_tbl:
            if child.tag.endswith("}tbl"):
                found_first_tbl = True
            continue
        body.remove(child)


def _replace_placeholders_in_paragraph(paragraph, placeholder_map: Dict[str, str]) -> None:
    if not paragraph.text:
        return

    text = paragraph.text
    new_text = text
    for ph, repl in placeholder_map.items():
        if ph in new_text:
            new_text = new_text.replace(ph, repl)

    if new_text == text:
        return

    paragraph.clear()
    paragraph.add_run(new_text)


# -----------------------------
# From-scratch document helpers
# -----------------------------

def _add_logo(doc: Document) -> None:
    logo_path = get_company_logo_path()
    if not logo_path:
        return

    try:
        logo_para = doc.add_paragraph()
        logo_run = logo_para.add_run()
        logo_run.add_picture(str(logo_path), width=Inches(2.0))
        logo_para.alignment = WD_ALIGN_PARAGRAPH.LEFT
        logo_para.paragraph_format.space_after = Pt(12)
    except Exception:
        # Fail silently (logo is non-critical)
        pass


def _add_title(doc: Document, title: str) -> None:
    clean_title = title.strip()
    if clean_title.startswith("**") and clean_title.endswith("**"):
        clean_title = clean_title[2:-2].strip()

    title_para = doc.add_paragraph()
    title_run = title_para.add_run(clean_title)
    title_run.font.size = Pt(18)
    title_run.font.bold = True
    title_run.font.color.rgb = RGBColor(0, 0, 0)  # Black
    title_para.alignment = WD_ALIGN_PARAGRAPH.CENTER
    title_para.paragraph_format.space_after = Pt(12)

    doc.add_paragraph("_" * 80)


def _configure_styles(doc: Document) -> None:
    styles = doc.styles

    # Heading 1 - Black
    try:
        h1 = styles["Heading 1"]
        h1.font.size = Pt(18)
        h1.font.bold = True
        h1.font.color.rgb = RGBColor(0, 0, 0)  # Black
        h1.font.name = "Calibri"
    except Exception:
        pass

    # Heading 2 - Black
    try:
        h2 = styles["Heading 2"]
        h2.font.size = Pt(14)
        h2.font.bold = True
        h2.font.color.rgb = RGBColor(0, 0, 0)  # Black
        h2.font.name = "Calibri"
    except Exception:
        pass

    # Heading 3 - Black
    try:
        h3 = styles["Heading 3"]
        h3.font.size = Pt(12)
        h3.font.bold = True
        h3.font.color.rgb = RGBColor(0, 0, 0)  # Black
        h3.font.name = "Calibri"
    except Exception:
        pass

    # Normal
    try:
        normal = styles["Normal"]
        normal.font.name = "Calibri"
        normal.font.size = Pt(11)
        normal.font.color.rgb = RGBColor(0, 0, 0)
    except Exception:
        pass


def _add_header_table(doc: Document, header: Dict[str, str]) -> None:
    """
    Adds a simple 4x2 table at top if no template is used.
    """
    to_v = header.get("to", "")
    from_v = header.get("from", "")
    date_v = header.get("date", "")
    subject_v = header.get("subject", "")

    table = doc.add_table(rows=4, cols=2)
    table.style = "Table Grid"

    labels = ["To", "From", "Date", "Subject"]
    values = [to_v, from_v, date_v, subject_v]

    for i in range(4):
        table.cell(i, 0).text = labels[i]
        table.cell(i, 1).text = values[i]

        # Bold the label cell
        for run in table.cell(i, 0).paragraphs[0].runs:
            run.bold = True

    doc.add_paragraph()  # spacer


# -----------------------------
# Markdown cleaning + parsing
# -----------------------------

def _clean_llm_output(text: str, *, remove_disclaimer_sections: bool = False) -> str:
    """
    Light cleanup for LLM output (intro fluff, follow-up questions, optional disclaimer stripping).
    """
    lines = text.split("\n")
    cleaned = []
    skip_mode = False

    intro_patterns = [
        r"^here\s+is\s+(?:the\s+)?(?:requested\s+)?(?:comprehensive\s+)?tax\s+memo",
        r"^below\s+is\s+(?:the\s+)?(?:requested\s+)?(?:comprehensive\s+)?tax\s+memo",
        r"^i[\']?ve\s+(?:generated|prepared|created)",
        r"^i\s+have\s+prepared",
    ]

    followup_patterns = [
        r"^would\s+you\s+like",
        r"^please\s+let\s+me\s+know\s+if",
        r"^if\s+you\s+(?:need|would\s+like|want)",
        r"^feel\s+free\s+to",
        r"^don[\']?t\s+hesitate",
    ]

    disclaimer_headers = ["disclaimer", "important notice", "legal disclaimer", "confidentiality notice"]

    for i, line in enumerate(lines):
        s = line.strip()
        s_lower = s.lower()

        # Remove intro fluff only very early
        if i < 5 and any(re.match(p, s_lower, re.IGNORECASE) for p in intro_patterns):
            continue

        if remove_disclaimer_sections:
            if any(h in s_lower for h in disclaimer_headers) and (line.startswith("#") or s.isupper()):
                skip_mode = True
                continue

        if i > len(lines) - 10 and any(re.match(p, s_lower, re.IGNORECASE) for p in followup_patterns):
            continue

        if skip_mode:
            # Stop skipping when a new major markdown heading appears
            if line.startswith("# "):
                skip_mode = False
            else:
                continue

        cleaned.append(line)

    cleaned_text = "\n".join(cleaned)
    cleaned_text = re.sub(r"\n\s*\n\s*\n+", "\n\n", cleaned_text)
    return cleaned_text.strip()


def _extract_header_block(markdown_text: str) -> Tuple[Dict[str, str], str]:
    """
    Parses a header block like:
      **To:** ...
      **From:** ...
      **Date:** ...
      **Subject:** ...

    Returns (header_dict, remaining_markdown).
    """
    lines = markdown_text.splitlines()
    header: Dict[str, str] = {}
    remaining: list[str] = []

    for idx, line in enumerate(lines):
        m = HEADER_LINE_RE.match(line.strip())
        if m:
            key = m.group(1).strip().lower()
            val = m.group(2).strip()
            if key == "tax reference":
                key = "tax_reference"
            header[key] = val
        else:
            remaining = lines[idx:]
            break
    else:
        remaining = []

    # Normalise keys we use later
    mapped = {
        "to": header.get("to", ""),
        "from": header.get("from", ""),
        "date": header.get("date", ""),
        "subject": header.get("subject", ""),
        "tax_reference": header.get("tax_reference", ""),
    }
    # Drop empty values
    mapped = {k: v for k, v in mapped.items() if v}
    return mapped, "\n".join(remaining).lstrip("\n")


def _strip_leading_h1(markdown_text: str, expected_title: str) -> str:
    """
    If the first non-empty line is '# {expected_title}', remove it.
    """
    lines = markdown_text.splitlines()
    out = []
    removed = False

    for i, line in enumerate(lines):
        if not removed and line.strip():
            m = H1_RE.match(line.strip())
            if m and m.group(1).strip().lower() == expected_title.strip().lower():
                removed = True
                continue
            removed = True
        out.append(line)

    return "\n".join(out).lstrip("\n")


def _render_markdown_to_doc(doc: Document, markdown_text: str) -> None:
    """
    Parse markdown and render it into the Word document.
    Handles headers, bold, italic, bullet lists, numbered lists, and tables.
    """
    lines = markdown_text.split("\n")
    i = 0

    while i < len(lines):
        line = lines[i]
        stripped = line.strip()

        # Skip empty lines
        if not stripped:
            i += 1
            continue

        # Horizontal rule: ignore or add spacing
        if stripped in ("---", "***", "___"):
            doc.add_paragraph()
            i += 1
            continue

        # Code blocks
        if stripped.startswith("```"):
            i += 1
            code_lines = []
            while i < len(lines) and not lines[i].strip().startswith("```"):
                code_lines.append(lines[i])
                i += 1

            if code_lines:
                para = doc.add_paragraph()
                para.paragraph_format.left_indent = Pt(36)
                para.paragraph_format.space_before = Pt(6)
                para.paragraph_format.space_after = Pt(6)
                run = para.add_run("\n".join(code_lines))
                run.font.name = "Courier New"
                run.font.size = Pt(9)
                run.font.color.rgb = RGBColor(50, 50, 50)

            i += 1  # skip closing ```
            continue

        # Standalone bold line => treat as Heading 2
        standalone_bold_match = re.match(r"^\*\*(.+)\*\*\s*$", stripped)
        if standalone_bold_match:
            title = standalone_bold_match.group(1).strip()
            doc.add_heading(title, level=2)
            i += 1
            continue

        # Markdown headings
        if stripped.startswith("# "):
            doc.add_heading(stripped[2:].strip(), level=1)
            i += 1
            continue
        if stripped.startswith("## "):
            doc.add_heading(stripped[3:].strip(), level=2)
            i += 1
            continue
        if stripped.startswith("### "):
            doc.add_heading(stripped[4:].strip(), level=3)
            i += 1
            continue
        if stripped.startswith("#### "):
            doc.add_heading(stripped[5:].strip(), level=4)
            i += 1
            continue

        # Bullet lists
        if stripped.startswith("- ") or stripped.startswith("* "):
            bullet_text = stripped[2:]
            para = doc.add_paragraph(style="List Bullet")
            _add_formatted_text(para, bullet_text)
            i += 1
            continue

        # Numbered lists
        if re.match(r"^\d+\.\s", stripped):
            number_text = re.sub(r"^\d+\.\s", "", stripped)
            para = doc.add_paragraph(style="List Number")
            _add_formatted_text(para, number_text)
            i += 1
            continue

        # Tables (require separator row with dashes)
        if (
            "|" in line
            and i + 1 < len(lines)
            and "|" in lines[i + 1]
            and re.match(r"^\s*\|?[\s:\-|]+\|?\s*$", lines[i + 1])
        ):
            table_lines = []
            while i < len(lines) and "|" in lines[i]:
                table_lines.append(lines[i])
                i += 1
            if len(table_lines) >= 2:
                _add_table_to_doc(doc, table_lines)
            continue

        # Regular paragraph
        para = doc.add_paragraph()
        _add_formatted_text(para, stripped)
        i += 1


def _add_formatted_text(paragraph, text: str) -> None:
    """
    Add text to a paragraph with inline formatting (bold, italic, code).
    """
    if not text:
        return

    i = 0
    while i < len(text):
        # Bold+italic (***text***)
        if text[i : i + 3] == "***":
            end = text.find("***", i + 3)
            if end != -1:
                run = paragraph.add_run(text[i + 3 : end])
                run.bold = True
                run.italic = True
                i = end + 3
                continue

        # Bold (**text**)
        if text[i : i + 2] == "**":
            end = text.find("**", i + 2)
            if end != -1:
                run = paragraph.add_run(text[i + 2 : end])
                run.bold = True
                i = end + 2
                continue

        # Italic (*text*)
        if text[i] == "*" and (i + 1 >= len(text) or text[i + 1] != "*"):
            end = i + 1
            while end < len(text):
                if text[end] == "*" and (end + 1 >= len(text) or text[end + 1] != "*"):
                    run = paragraph.add_run(text[i + 1 : end])
                    run.italic = True
                    i = end + 1
                    break
                end += 1
            else:
                paragraph.add_run(text[i])
                i += 1
            continue

        # Inline code (`text`)
        if text[i] == "`":
            end = text.find("`", i + 1)
            if end != -1:
                run = paragraph.add_run(text[i + 1 : end])
                run.font.name = "Courier New"
                run.font.size = Pt(10)
                i = end + 1
                continue

        # Regular text
        regular = []
        while i < len(text) and text[i] not in ("*", "`"):
            regular.append(text[i])
            i += 1

        if regular:
            paragraph.add_run("".join(regular))


def _add_table_to_doc(doc: Document, table_lines: list[str]) -> None:
    """
    Add a markdown table to the document with a clean grid style.
    """
    from docx.oxml import parse_xml
    from docx.oxml.ns import nsdecls

    if len(table_lines) < 2:
        return

    header_line = table_lines[0]
    headers = [cell.strip() for cell in header_line.split("|")[1:-1]]

    # data starts after separator row
    data_lines = table_lines[2:]
    if not data_lines:
        return

    table = doc.add_table(rows=1, cols=len(headers))
    table.style = "Light Grid Accent 1"

    # Header styling (Company blue)
    header_cells = table.rows[0].cells
    for idx, header in enumerate(headers):
        cell = header_cells[idx]

        shading = parse_xml(r'<w:shd {} w:fill="2A8FBD"/>'.format(nsdecls("w")))
        cell._element.get_or_add_tcPr().append(shading)

        p = cell.paragraphs[0]
        p.clear()
        _add_formatted_text(p, header)

        for run in p.runs:
            run.font.bold = True
            run.font.color.rgb = RGBColor(255, 255, 255)
            run.font.name = "Calibri"

    # Data rows
    for line in data_lines:
        cells_data = [cell.strip() for cell in line.split("|")[1:-1]]
        if len(cells_data) != len(headers):
            continue

        row_cells = table.add_row().cells
        for idx, cell_data in enumerate(cells_data):
            p = row_cells[idx].paragraphs[0]
            p.clear()
            _add_formatted_text(p, cell_data)

            for run in p.runs:
                run.font.name = "Calibri"
