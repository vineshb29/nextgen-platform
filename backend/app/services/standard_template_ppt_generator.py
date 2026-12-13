
"""
Standard Template PPT Generator
===============================

Uses a provided PPTX template as the canonical output style.
- Preserves the original cover and back cover slides from the template
- Fills title/date and content placeholders
- Inserts middle slides using a consistent content layout
"""

import io
from datetime import datetime
from typing import List, Dict, Any, Optional
from pathlib import Path

from pptx import Presentation
from pptx.enum.shapes import PP_PLACEHOLDER


class StandardTemplatePPTGenerator:
    def __init__(self, template_path: Optional[str] = None):
        base = Path(__file__).resolve().parents[1]
        default_path = base / "assets" / "templates" / "standard_output.pptx"
        self.template_path = Path(template_path) if template_path else default_path
        if not self.template_path.exists():
            print(f"[STD-TEMPLATE] Template not found: {self.template_path}")
            raise FileNotFoundError(f"Template not found: {self.template_path}")

    # -----------------------
    # public API
    # -----------------------
    def generate(
        self,
        slides_data: List[Dict[str, Any]],
        title: str,
        subtitle: str = "",
        client_name: str = "",
    ) -> io.BytesIO:
        print(f"[STD-TEMPLATE] Loading template: {self.template_path}")
        prs = Presentation(str(self.template_path))
        print(f"[STD-TEMPLATE] Slides in template: {len(prs.slides)}")

        if len(prs.slides) < 2:
            raise ValueError("Template must contain at least cover + back cover slides")

        cover = prs.slides[0]
        back = prs.slides[-1]

        # Remove middle slides from template
        for i in range(len(prs.slides) - 2, 0, -1):
            self._delete_slide(prs, i)
        print(f"[STD-TEMPLATE] After cleanup, slides={len(prs.slides)} (cover+back)")

        # Update cover slide
        self._update_cover(cover, title=title, subtitle=subtitle)
        print(f"[STD-TEMPLATE] Cover updated: title='{title}' subtitle='{subtitle}'")

        # Insert middle slides
        middle = slides_data[1:-1] if len(slides_data) >= 2 else slides_data
        for s in middle:
            layout_name = "Create Layout 1"
            if str(s.get("type", "")).lower() in {"section_title", "section", "header"}:
                layout_name = "Pull-out slide"
            layout = self._find_layout(prs, layout_name)
            print(f"[STD-TEMPLATE] Adding slide with layout: {layout.name}")
            slide = prs.slides.add_slide(layout)
            self._fill_content_slide(slide, s)

        # Move back cover to the end (after we added slides)
        self._move_slide_to_end(prs, back)

        # Update back cover with context
        self._update_back_cover(back, title=title, client_name=client_name)
        print("[STD-TEMPLATE] Back cover updated")

        out = io.BytesIO()
        prs.save(out)
        out.seek(0)
        return out

    # -----------------------
    # helpers
    # -----------------------
    def _find_layout(self, prs: Presentation, name: str):
        for layout in prs.slide_layouts:
            if (layout.name or "").strip().lower() == name.strip().lower():
                return layout
        # fallback to first layout
        return prs.slide_layouts[0]

    def _delete_slide(self, prs: Presentation, index: int):
        slide_id = prs.slides._sldIdLst[index]
        rel_id = slide_id.rId
        prs.part.drop_rel(rel_id)
        prs.slides._sldIdLst.remove(slide_id)

    def _move_slide_to_end(self, prs: Presentation, slide):
        # Move existing slide to end of the slide id list
        target_id = slide.slide_id
        sldIdLst = prs.slides._sldIdLst
        found = None
        for sldId in list(sldIdLst):
            if int(sldId.id) == int(target_id):
                found = sldId
                break
        if found is not None:
            sldIdLst.remove(found)
            sldIdLst.append(found)

    def _today_string(self) -> str:
        # Format: 9 February 2026 (no leading zero)
        now = datetime.now()
        day = str(int(now.strftime("%d")))
        return f"{day} {now.strftime('%B %Y')}"

    def _update_cover(self, slide, title: str, subtitle: str):
        date_text = self._today_string()

        # Update title placeholder or title-like text box
        self._set_text_by_placeholder(slide, PP_PLACEHOLDER.TITLE, title)
        self._set_text_by_name_contains(slide, ["title", "titel"], title, prefer_empty=True)

        # Update subtitle placeholder if present
        if subtitle:
            self._set_text_by_placeholder(slide, PP_PLACEHOLDER.BODY, subtitle)

        # Update date fields if present
        self._set_text_by_name_exact(slide, "Date", date_text)
        self._set_text_by_name_exact(slide, "TextBox 5", date_text)

    def _update_back_cover(self, slide, title: str, client_name: str):
        # Keep standard "About Company" but add context to contact block
        contact_block = (
            "FOR MORE INFORMATION, PLEASE CONTACT\n\n"
            f"{client_name or 'Company'}\n"
            "Contact person\n"
            "Company Consulting B.V.\n\n"
            f"Topic: {title}"
        )

        self._set_text_by_name_exact(slide, "Title 4", contact_block)

    def _fill_content_slide(self, slide, data: Dict[str, Any]):
        title = data.get("title") or ""
        bullets = data.get("bullets") or []
        content = data.get("content") or ""

        # Title placeholder
        self._set_text_by_placeholder(slide, PP_PLACEHOLDER.TITLE, title)
        self._set_text_by_name_contains(slide, ["title"], title, prefer_empty=True)

        # Content placeholder (BODY/OBJECT)
        body_ph = self._find_first_placeholder(slide, [PP_PLACEHOLDER.BODY, PP_PLACEHOLDER.OBJECT])
        if body_ph is None:
            return

        tf = body_ph.text_frame
        tf.clear()

        # Paragraphs from content
        if isinstance(content, list):
            paragraphs = [str(x) for x in content if str(x).strip()]
        else:
            paragraphs = [p.strip() for p in str(content).split("\n") if p.strip()]

        for p_text in paragraphs:
            p = tf.paragraphs[0] if not tf.paragraphs else tf.add_paragraph()
            p.text = p_text
            p.level = 0

        # Bullets
        for b in bullets:
            if isinstance(b, dict):
                b_text = b.get("text") or ""
            else:
                b_text = str(b)
            if not b_text.strip():
                continue
            p = tf.add_paragraph()
            p.text = b_text.strip()
            p.level = 0
            p.font.bold = False

    def _find_first_placeholder(self, slide, types):
        for ph in slide.placeholders:
            try:
                if ph.placeholder_format.type in types:
                    return ph
            except Exception:
                continue
        return None

    def _set_text_by_placeholder(self, slide, placeholder_type, text: str):
        if not text:
            return
        for ph in slide.placeholders:
            try:
                if ph.placeholder_format.type == placeholder_type:
                    ph.text = text
                    return
            except Exception:
                continue

    def _set_text_by_name_exact(self, slide, name: str, text: str):
        if not text:
            return
        for shape in slide.shapes:
            if shape.name == name and hasattr(shape, "text"):
                shape.text = text
                return

    def _set_text_by_name_contains(self, slide, needles, text: str, prefer_empty: bool = False):
        if not text:
            return
        needles_l = [n.lower() for n in needles]
        candidates = []
        for shape in slide.shapes:
            if not hasattr(shape, "text"):
                continue
            name = (shape.name or "").lower()
            if any(n in name for n in needles_l):
                candidates.append(shape)
        if not candidates:
            return
        # Prefer empty text boxes
        if prefer_empty:
            for shape in candidates:
                if not shape.text.strip():
                    shape.text = text
                    return
        candidates[0].text = text
