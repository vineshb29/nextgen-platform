from __future__ import annotations

import re
from io import BytesIO
from pathlib import Path
from typing import List, Dict, Any, Optional, Tuple

from pptx import Presentation
from pptx.util import Pt, Inches, Emu
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN, MSO_AUTO_SIZE
from pptx.enum.chart import XL_CHART_TYPE, XL_LEGEND_POSITION
from pptx.enum.shapes import PP_PLACEHOLDER
from pptx.chart.data import CategoryChartData


class PPTGenerator:
    """
    FIXED VERSION — CLEAN TEMPLATE LOAD
    -----------------------------------

    * Loads base_template.pptx ONLY for theme + layout
    * Removes all embedded slides (e.g., ESG slides)
    * Ensures every deck is built from a CLEAN shell

    Expected slide payload shape:

        {
            "type": "section_header" | "bullet_points",
            "title": "Slide Title",
            "content": ["Paragraph text"],
            "bullets": ["Bullet 1", "Bullet 2"],
            "layout": "two_column" | "table" | "chart",
            "table": {...},
            "chart": {...},
            "images": [{"path": "..."}]
        }
    """

    # Company Brand Colors (matching company_template.html)
    BRAND_COLORS = {
        "company_blue": RGBColor(42, 143, 189),       # #2A8FBD - primary blue
        "company_dark_blue": RGBColor(27, 42, 74),    # #1b2a4a - dark blue for headers
        "company_green": RGBColor(63, 143, 90),     # #3F8F5A - accent green
        "company_gray": RGBColor(84, 84, 84),        # #545454 - body text gray
        "light_gray": RGBColor(244, 244, 244),   # #f4f4f4 - background gray
        "white": RGBColor(255, 255, 255),        # #ffffff - white
        # Legacy color aliases for backwards compatibility
        "purple": RGBColor(27, 42, 74),           # mapped to dark_blue
        "orange": RGBColor(63, 143, 90),        # mapped to green (accent)
        "dark_blue": RGBColor(27, 42, 74),        # #1b2a4a
        "dark_gray": RGBColor(84, 84, 84),       # #545454
    }

    TITLE_FONT = "Arial"
    BODY_FONT = "Arial"
    # Template (1).pptx widescreen size (13.333 x 7.5)
    TEMPLATE_SLIDE_WIDTH = Emu(12192000)
    TEMPLATE_SLIDE_HEIGHT = Emu(6858000)
    # Placeholder coordinates aligned to Template (1).pptx side-image content slides
    SIDE_IMAGE_TITLE_TOP = Inches(0.5)
    SIDE_IMAGE_TITLE_HEIGHT = Inches(1.0)
    SIDE_IMAGE_BODY_TOP = Inches(1.62)
    SIDE_IMAGE_BODY_HEIGHT = Inches(4.88)

    # ----------------------------------------------------------------------
    # INIT — LOAD TEMPLATE BUT STRIP ALL SLIDES
    # ----------------------------------------------------------------------
    def __init__(self):
        # Template is in backend/templates/Template.pptx (repo standard)
        clean_template = Path(__file__).parent.parent.parent / "CleanTemplate.pptx"
        assets_template = (
            Path(__file__).parent.parent / "assets" / "templates" / "standard_output.pptx"
        )
        repo_template = Path(__file__).parent.parent.parent / "templates" / "Template.pptx"
        fallback_template = Path(__file__).parent.parent.parent / "Template blank.pptx"

        # Assets (backgrounds/logos)
        assets_dir = Path(__file__).parent.parent / "assets"
        self.asset_logo = assets_dir / "company_logo.png"
        self.asset_logo_white = assets_dir / "company_logo_white.png"
        self.asset_cover_bg = assets_dir / "company_pixelated_design.png"
        self.asset_closing_bg = assets_dir / "company_closing_slide_design.png"
        self.asset_content_bg = assets_dir / "company_pixelated_gray_transparent.png"
        self.asset_content_bg_alt = assets_dir / "company_pixelated_gray_new.png"
        self.asset_content_bg_alt2 = assets_dir / "company_pixelated_gray.png"
        self.asset_footer = assets_dir / "tax-memo-footer.png"
        self.asset_watermark = assets_dir / "pixel-watermark.png"
        self.asset_blue_pixels = assets_dir / "company_pixelated_design.png"

        template_assets = assets_dir / "template_v1"
        self.template_cover_bg = template_assets / "cover_bg.jpeg"
        self.template_cover_logo = template_assets / "cover_logo.png"
        self.template_section_bg = template_assets / "section_bg.jpeg"
        self.template_section_logo = template_assets / "section_logo.png"
        self.template_collab_bg = template_assets / "collab_bg.jpeg"
        self.template_closing_right = template_assets / "closing_right.png"
        self.template_content_left = [
            template_assets / "content_left_1.jpeg",
            template_assets / "content_left_2.jpeg",
        ]
        # Template (1).pptx logos: image1 = dark/black text, image3 = white text
        self.template_logo_black = template_assets / "all" / "image1.png"
        self.template_logo_white = template_assets / "all" / "image3.png"

        if clean_template.exists():
            self.template_path = clean_template.resolve()
        elif assets_template.exists():
            self.template_path = assets_template.resolve()
        elif repo_template.exists():
            self.template_path = repo_template.resolve()
        else:
            self.template_path = fallback_template.resolve()
        self._reset_presentation()

        # Layout detection
        self.LAYOUT_TITLE = self._find_layout_index("title slide", default=0)
        self.LAYOUT_TITLE_AND_CONTENT = self._find_layout_index(
            "title and content", default=1
        )
        self.LAYOUT_SECTION_HEADER = self._find_layout_index("section", default=2)
        self.LAYOUT_TWO_CONTENT = self._find_layout_index("two content", default=3)
        self.LAYOUT_BLANK = self._find_layout_index("blank", default=6)
        
        # Legacy background setup (Templates/Slides) removed.
        # Use assets-based backgrounds in slide builders instead.
        # Prefer template_v1 logos for embedding (black logo on light slides)
        if self.template_logo_black.exists():
            self.logo_path = self.template_logo_black
        elif self.asset_logo.exists():
            self.logo_path = self.asset_logo
        else:
            self.logo_path = None
        # White logo for closing slide — resolve eagerly so SVG failures
        # fall back to the PNG asset rather than silently producing no logo.
        resolved_white = (
            self._resolve_logo_path(self.template_logo_white)
            if self.template_logo_white.exists()
            else None
        )
        if resolved_white:
            self.logo_white_path = resolved_white
        elif self.asset_logo_white.exists():
            self.logo_white_path = self.asset_logo_white
        else:
            self.logo_white_path = None
        self.used_backgrounds = set()

    # ----------------------------------------------------------------------
    # Load template → DELETE EXISTING SLIDES → keep theme + layouts
    # ----------------------------------------------------------------------
    def _reset_presentation(self):
        """Load template and remove all existing content slides."""
        if self.template_path.exists():
            print(f"-> Loading clean template: {self.template_path}")
            prs = Presentation(str(self.template_path))
        else:
            print("[WARN] Template missing, using default PowerPoint theme")
            prs = Presentation()

        # DELETE ALL EXISTING SLIDES (fixes ESG slides issue)
        while len(prs.slides) > 0:
            slide_id = prs.slides._sldIdLst[0]
            rel_id = slide_id.rId
            prs.part.drop_rel(rel_id)
            prs.slides._sldIdLst.remove(slide_id)

        # Keep the exact canvas size used in Template (1).pptx so coordinates align.
        prs.slide_width = self.TEMPLATE_SLIDE_WIDTH
        prs.slide_height = self.TEMPLATE_SLIDE_HEIGHT

        self.prs = prs

    # ----------------------------------------------------------------------
    # Layout lookup
    # ----------------------------------------------------------------------
    def _find_layout_index(self, keyword: str, default: int) -> int:
        keyword = keyword.lower()
        for idx, layout in enumerate(self.prs.slide_layouts):
            if keyword in (layout.name or "").lower():
                return idx
        return default

    # ----------------------------------------------------------------------
    # Background Images & Logo Setup
    # ----------------------------------------------------------------------
    def _get_random_background(self, pool: List[Path]) -> Optional[Path]:
        """Get a random background from pool, avoiding already used ones."""
        import random
        if not hasattr(self, "used_backgrounds"):
            self.used_backgrounds = set()
        available = [bg for bg in pool if str(bg) not in self.used_backgrounds and bg.exists()]
        if not available:
            available = [bg for bg in pool if bg.exists()]
        if available:
            chosen = random.choice(available)
            self.used_backgrounds.add(str(chosen))
            return chosen
        return None
    
    def _add_background_image(self, slide, image_path: Path, full_slide: bool = True, 
                              left_side: bool = False, width_ratio: float = 0.35):
        """Add a background image to the slide."""
        if not image_path or not image_path.exists():
            return
        
        if full_slide:
            # Full slide background
            left = Inches(0)
            top = Inches(0)
            width = Inches(13.333)
            height = Inches(7.5)
        elif left_side:
            # Left side image (like content slides with side image)
            left = Inches(0)
            top = Inches(0)
            width = Inches(13.333 * width_ratio)
            height = Inches(7.5)
        else:
            return
        
        pic = slide.shapes.add_picture(str(image_path), left, top, width=width, height=height)
        # Send to back
        slide.shapes._spTree.remove(pic._element)
        slide.shapes._spTree.insert(2, pic._element)
    
    def _add_logo(self, slide, position: str = "top_right"):
        """Add Company logo to slide."""
        logo_path = self._resolve_logo_path(self.logo_path)
        if not logo_path or not logo_path.exists():
            return
        
        # Logo positioning (based on Company templates)
        if position == "top_right":
            # Match Template (1) logo size/position
            self._add_logo_emu(
                slide, logo_path, 10866053, 278965, 900000, 378445, as_background=True
            )
        elif position == "bottom_left":
            self._safe_add_picture(
                slide, logo_path, Inches(0.5), Inches(6.8), width=Inches(1.2), z_index=3
            )
        else:
            self._add_logo_emu(
                slide, logo_path, 10866053, 278965, 900000, 378445, as_background=True
            )

    def _add_logo_emu(
        self,
        slide,
        logo_path: Path,
        left: int,
        top: int,
        width: int,
        height: int,
        as_background: bool = False,
    ):
        logo_path = self._resolve_logo_path(logo_path)
        if not logo_path or not logo_path.exists():
            return
        self._safe_add_picture(
            slide,
            logo_path,
            Emu(left),
            Emu(top),
            width=Emu(width),
            height=Emu(height),
            z_index=3 if as_background else None,
            lock_position=as_background,
        )

    def _resolve_logo_path(self, logo_path: Optional[Path]) -> Optional[Path]:
        if not logo_path or not logo_path.exists():
            return None
        if logo_path.suffix.lower() != ".svg":
            return logo_path
        return self._convert_svg_to_png(logo_path)

    def _convert_svg_to_png(self, svg_path: Path) -> Optional[Path]:
        """Convert SVG logo to PNG for python-pptx (PIL) compatibility."""
        try:
            import tempfile
            out_dir = Path(tempfile.gettempdir()) / "company_logo_cache"
            out_dir.mkdir(parents=True, exist_ok=True)
            out_path = out_dir / f"{svg_path.stem}.png"
            if out_path.exists():
                return out_path

            # Prefer cairosvg if available
            try:
                import cairosvg  # type: ignore

                cairosvg.svg2png(url=str(svg_path), write_to=str(out_path))
                return out_path if out_path.exists() else None
            except Exception as exc:
                print(f"[PPT GENERATOR] WARN: SVG conversion via cairosvg failed: {exc}")

            # Try rsvg-convert if installed
            try:
                import subprocess
                import shutil

                rsvg = shutil.which("rsvg-convert")
                if rsvg:
                    subprocess.check_call([rsvg, str(svg_path), "-o", str(out_path)])
                    return out_path if out_path.exists() else None
            except Exception as exc:
                print(f"[PPT GENERATOR] WARN: SVG conversion via rsvg-convert failed: {exc}")

            # Try inkscape if installed
            try:
                import subprocess
                import shutil

                inkscape = shutil.which("inkscape")
                if inkscape:
                    subprocess.check_call(
                        [inkscape, str(svg_path), "--export-type=png", f"--export-filename={out_path}"]
                    )
                    return out_path if out_path.exists() else None
            except Exception as exc:
                print(f"[PPT GENERATOR] WARN: SVG conversion via inkscape failed: {exc}")

            print("[PPT GENERATOR] WARN: No SVG converter available; skipping SVG logo.")
            return None
        except Exception as exc:
            print(f"[PPT GENERATOR] WARN: SVG conversion failed: {exc}")
            return None

    def _add_watermark(self, slide):
        # Disabled to avoid gray pixel overlay on slides.
        return

    def _clear_layout_shapes(self, slide):
        """Remove any shapes coming from the slide layout/master."""
        for shape in list(slide.shapes):
            try:
                slide.shapes._spTree.remove(shape._element)
            except Exception:
                pass

    def _add_blue_pixels(self, slide):
        if not self.asset_blue_pixels.exists():
            return
        # Bottom-right pixel corner
        width = Inches(4.8)
        height = Inches(1.8)
        left = Inches(13.333) - width
        top = Inches(7.5) - height
        try:
            pic = slide.shapes.add_picture(
                str(self.asset_blue_pixels), left, top, width=width, height=height
            )
            # send behind content
            slide.shapes._spTree.insert(2, pic._element)
        except Exception as exc:
            print(f"[PPT GENERATOR] [WARN] Skipping blue pixels: {exc}")

    def _add_footer_image(self, slide):
        if self.asset_footer.exists():
            self._safe_add_picture(
                slide, self.asset_footer, Inches(0), Inches(7.0), width=Inches(13.333)
            )

    def _safe_add_picture(
        self,
        slide,
        image_path: Path,
        left,
        top,
        width=None,
        height=None,
        z_index: Optional[int] = None,
        lock_position: bool = False,
    ):
        if not image_path or not image_path.exists():
            return
        try:
            if width is not None and height is not None:
                pic = slide.shapes.add_picture(
                    str(image_path), left, top, width=width, height=height
                )
            elif width is not None:
                pic = slide.shapes.add_picture(str(image_path), left, top, width=width)
            else:
                pic = slide.shapes.add_picture(str(image_path), left, top)
            if z_index is not None:
                self._send_shape_to_index(slide, pic, z_index)
            if lock_position:
                self._lock_picture_shape(pic)
        except Exception as exc:
            print(f"[PPT GENERATOR] [WARN] Skipping image {image_path.name}: {exc}")

    def _send_shape_to_index(self, slide, shape, index: int):
        try:
            sp = shape._element
            sp_tree = slide.shapes._spTree
            sp_tree.remove(sp)
            if index < 0:
                index = 0
            if index > len(sp_tree):
                index = len(sp_tree)
            sp_tree.insert(index, sp)
        except Exception as exc:
            print(f"[PPT GENERATOR] [WARN] Could not reorder shape: {exc}")

    def _lock_picture_shape(self, shape):
        """Prevent accidental move/resize/select of background-like logo shapes."""
        try:
            from pptx.oxml.ns import qn

            locks = shape._element.find(".//" + qn("a:picLocks"))
            if locks is None:
                return
            locks.set("noSelect", "1")
            locks.set("noMove", "1")
            locks.set("noResize", "1")
        except Exception as exc:
            print(f"[PPT GENERATOR] [WARN] Could not lock picture shape: {exc}")

    def _fit_text_frame(
        self,
        tf,
        max_size: int,
        bold: bool = False,
        font_family: Optional[str] = None,
        min_size: int = 7,
    ):
        if not tf:
            return
        try:
            tf.word_wrap = True
            tf.auto_size = MSO_AUTO_SIZE.TEXT_TO_FIT_SHAPE
            font_file = Path("C:/Windows/Fonts/arial.ttf")
            # Try progressively smaller max sizes for dense content.
            for size in range(max_size, min_size - 1, -1):
                tf.fit_text(
                    font_family=font_family or self.BODY_FONT,
                    max_size=size,
                    bold=bold,
                    font_file=str(font_file) if font_file.exists() else None,
                )
                if tf.paragraphs and tf.paragraphs[0].font.size:
                    break
        except Exception as exc:
            print(f"[PPT GENERATOR] [WARN] Text autofit failed: {exc}")

    def _compute_body_font_size(self, items: List[str], default_size: int = 11) -> int:
        if not items:
            return default_size
        item_count = len(items)
        longest = max(len(str(i or "")) for i in items)
        total_chars = sum(len(str(i or "")) for i in items)

        size = default_size
        if item_count >= 9 or longest >= 95:
            size = 10
        if item_count >= 13 or longest >= 120:
            size = 9
        if item_count >= 16 or longest >= 145 or total_chars >= 900:
            size = 8
        return size

    def _compute_title_font_size(self, title: str, has_side_image: bool) -> int:
        length = len((title or "").strip())
        if has_side_image:
            if length >= 90:
                return 16
            if length >= 65:
                return 18
            if length >= 45:
                return 20
            return 24
        if length >= 110:
            return 18
        if length >= 80:
            return 20
        if length >= 55:
            return 22
        return 26

    def _inches_from_emu(self, value: int) -> float:
        return value / 914400.0

    def _to_float(self, value: Any) -> Optional[float]:
        if isinstance(value, bool):
            return None
        if isinstance(value, (int, float)):
            return float(value)
        if value is None:
            return None
        text = str(value).strip()
        if not text:
            return None
        # Keep percentage values as whole numbers (e.g., "35%" -> 35.0) for readability.
        text = text.replace(",", "")
        text = text.replace("$", "").replace("EUR", "").replace("eur", "")
        match = re.search(r"[-+]?\d*\.?\d+", text)
        if not match:
            return None
        try:
            return float(match.group(0))
        except Exception:
            return None

    def _extract_numeric_pairs(self, lines: List[str]) -> List[Tuple[str, float]]:
        pairs: List[Tuple[str, float]] = []
        for raw in lines:
            line = (raw or "").strip()
            if not line:
                continue
            match = re.match(
                r"^\s*([^:;\-|=]+?)\s*[:;\-|=]\s*([-+]?\$?\d[\d,]*(?:\.\d+)?%?)\s*$",
                line,
            )
            if not match:
                continue
            label = match.group(1).strip(" -")
            number = self._to_float(match.group(2))
            if label and number is not None:
                pairs.append((label, number))
        return pairs

    def _extract_markdown_table(self, lines: List[str]) -> Optional[Dict[str, Any]]:
        table_lines = [ln.strip() for ln in lines if "|" in (ln or "")]
        if len(table_lines) < 2:
            return None

        parsed_rows: List[List[str]] = []
        for line in table_lines:
            parts = [part.strip() for part in line.strip().strip("|").split("|")]
            if parts:
                parsed_rows.append(parts)

        if len(parsed_rows) < 2:
            return None

        # Skip markdown separator row like |---|---|
        if len(parsed_rows) >= 2 and all(re.match(r"^:?-{2,}:?$", p or "") for p in parsed_rows[1]):
            header = parsed_rows[0]
            body = parsed_rows[2:]
        else:
            header = parsed_rows[0]
            body = parsed_rows[1:]

        if not header or not body:
            return None

        return {"columns": header, "rows": body}

    def _extract_csv_table(self, lines: List[str]) -> Optional[Dict[str, Any]]:
        csv_lines = [ln.strip() for ln in lines if "," in (ln or "")]
        if len(csv_lines) < 2:
            return None
        rows = [[p.strip() for p in ln.split(",")] for ln in csv_lines]
        col_count = len(rows[0])
        if col_count < 2:
            return None
        if any(len(r) != col_count for r in rows[1:]):
            return None
        return {"columns": rows[0], "rows": rows[1:]}

    def _palette_from_name(self, palette_name: str, count: int) -> List[RGBColor]:
        count = max(1, min(12, count))
        palette_name = (palette_name or "deep").lower().strip()
        rgb_values: List[Tuple[int, int, int]] = []

        # Prefer seaborn palettes when available; fallback to brand-safe palette.
        try:
            import seaborn as sns  # type: ignore

            colors = sns.color_palette(palette_name, count)
            for color in colors:
                rgb_values.append(tuple(int(max(0, min(255, channel * 255))) for channel in color))
        except Exception:
            fallback = [
                (42, 143, 189),   # Company blue
                (63, 143, 90),  # Company green
                (27, 42, 74),     # Company dark blue
                (132, 132, 132), # gray
                (102, 45, 145),  # legacy purple
                (255, 153, 0),   # orange accent
            ]
            for i in range(count):
                rgb_values.append(fallback[i % len(fallback)])

        return [RGBColor(r, g, b) for r, g, b in rgb_values]

    def _normalize_chart_def(
        self,
        chart_def: Optional[Dict[str, Any]],
        content: Optional[List[str]] = None,
        bullets: Optional[List[str]] = None,
    ) -> Optional[Dict[str, Any]]:
        cdef = dict(chart_def or {})
        chart_type = str(cdef.get("type") or "bar").lower().strip()
        if chart_type in {"column", "columns"}:
            chart_type = "bar"
        if chart_type in {"donut"}:
            chart_type = "doughnut"

        categories = list(cdef.get("categories") or [])
        series_list: List[Dict[str, Any]] = []

        # Preferred format: {"series":[{"name":"A","values":[...]}, ...], "categories":[...]}
        raw_series = cdef.get("series")
        if isinstance(raw_series, list):
            for idx, item in enumerate(raw_series):
                if isinstance(item, dict):
                    name = item.get("name") or f"Series {idx + 1}"
                    values = item.get("values") or []
                else:
                    name = f"Series {idx + 1}"
                    values = item if isinstance(item, list) else []
                numeric_values = [self._to_float(v) for v in values]
                numeric_values = [v for v in numeric_values if v is not None]
                if numeric_values:
                    series_list.append({"name": str(name), "values": numeric_values})

        # Backward-compatible single-series format
        if not series_list and cdef.get("values") is not None:
            values = [self._to_float(v) for v in (cdef.get("values") or [])]
            values = [v for v in values if v is not None]
            if values:
                series_list.append(
                    {
                        "name": cdef.get("series_name") or "Series 1",
                        "values": values,
                    }
                )

        # Dataset format: {"data":[{"country":"NL","q1":1.2,"q2":2.1}]}
        if not series_list and isinstance(cdef.get("data"), list):
            rows = [r for r in cdef.get("data") if isinstance(r, dict)]
            if rows:
                category_key = cdef.get("category_field")
                if not category_key:
                    category_candidates = [
                        key
                        for key in rows[0].keys()
                        if isinstance(rows[0].get(key), str)
                    ]
                    category_key = category_candidates[0] if category_candidates else list(rows[0].keys())[0]
                categories = [str(r.get(category_key, "")) for r in rows]
                value_keys = cdef.get("value_fields")
                if not value_keys:
                    value_keys = [
                        key
                        for key in rows[0].keys()
                        if key != category_key and self._to_float(rows[0].get(key)) is not None
                    ]
                for key in value_keys or []:
                    vals = [self._to_float(r.get(key)) for r in rows]
                    vals = [v for v in vals if v is not None]
                    if vals:
                        series_list.append({"name": str(key), "values": vals})

        # Infer from narrative content if chart payload is missing/incomplete
        if not series_list:
            lines = [*(content or []), *(bullets or [])]
            pairs = self._extract_numeric_pairs(lines)
            if len(pairs) >= 2:
                categories = [label for label, _ in pairs]
                series_list.append(
                    {
                        "name": cdef.get("series_name") or "Value",
                        "values": [val for _, val in pairs],
                    }
                )

        if not series_list:
            return None

        if not categories:
            categories = [f"Item {i + 1}" for i in range(len(series_list[0]["values"]))]

        # Align all series lengths with categories
        target_len = min(len(categories), *(len(s["values"]) for s in series_list))
        if target_len <= 0:
            return None
        categories = categories[:target_len]
        for series in series_list:
            series["values"] = series["values"][:target_len]

        return {
            "type": chart_type,
            "categories": categories,
            "series": series_list,
            "show_data_labels": bool(cdef.get("show_data_labels", target_len <= 12)),
            "show_legend": bool(cdef.get("show_legend", len(series_list) > 1)),
            "number_format": cdef.get("number_format", "0.##"),
            "palette": cdef.get("palette", "deep"),
            "x_axis_title": cdef.get("x_axis_title"),
            "y_axis_title": cdef.get("y_axis_title"),
        }

    def _normalize_table_def(
        self,
        table_def: Optional[Dict[str, Any]],
        content: Optional[List[str]] = None,
        bullets: Optional[List[str]] = None,
    ) -> Optional[Dict[str, Any]]:
        tdef = dict(table_def or {})
        columns = list(tdef.get("columns") or [])
        rows = list(tdef.get("rows") or [])

        # Dataset format: {"data":[{"Country":"NL","Rate":"25.8%"}]}
        if (not columns or not rows) and isinstance(tdef.get("data"), list):
            data_rows = [r for r in tdef.get("data") if isinstance(r, dict)]
            if data_rows:
                columns = list(data_rows[0].keys())
                rows = [[str(row.get(col, "")) for col in columns] for row in data_rows]

        # Infer from markdown/csv in narrative
        if not columns or not rows:
            lines = [*(content or []), *(bullets or [])]
            parsed = self._extract_markdown_table(lines) or self._extract_csv_table(lines)
            if parsed:
                columns = parsed["columns"]
                rows = parsed["rows"]

        # Infer 2-column key-value table from bullets/paragraph lines
        if (not columns or not rows) and (content or bullets):
            pairs = self._extract_numeric_pairs([*(content or []), *(bullets or [])])
            if len(pairs) >= 2:
                columns = ["Metric", "Value"]
                rows = [[label, value] for label, value in pairs]

        if not columns or not rows:
            return None

        col_count = len(columns)
        normalized_rows: List[List[str]] = []
        for row in rows:
            values = list(row) if isinstance(row, (list, tuple)) else [row]
            values = [str(v) for v in values]
            if len(values) < col_count:
                values.extend([""] * (col_count - len(values)))
            elif len(values) > col_count:
                values = values[:col_count]
            normalized_rows.append(values)

        return {"columns": [str(c) for c in columns], "rows": normalized_rows[:30]}

    def _get_content_bounds(
        self,
        has_side_image: bool,
        reserve_logo_zone: bool = True,
    ):
        """
        Compute dynamic text bounds so text stays inside the visible content panel.
        """
        slide_width_in = self._inches_from_emu(self.prs.slide_width)

        if has_side_image:
            # Side-image layouts have a right visual panel that must stay empty.
            left_in = max(4.2, slide_width_in * 0.32)
            # Template-aligned right boundary near the logo without overlap.
            right_margin_in = 1.55 if reserve_logo_zone else 1.2
        else:
            left_in = 0.8
            right_margin_in = 1.4 if reserve_logo_zone else 0.9

        right_in = slide_width_in - right_margin_in
        min_width = 4.6 if has_side_image else 6.0
        if right_in - left_in < min_width:
            right_in = min(slide_width_in - 0.8, left_in + min_width)

        return Inches(left_in), Inches(max(1.0, right_in - left_in))

    # ----------------------------------------------------------------------
    # TEXT HELPERS
    # ----------------------------------------------------------------------
    def _set_text(
        self,
        shape,
        text: str,
        font_size: int = 28,
        bold: bool = False,
        color: Optional[RGBColor] = None,
        align: Optional[PP_ALIGN] = None,
        is_title: bool = True,
    ):
        if shape is None or not hasattr(shape, "text_frame"):
            return

        tf = shape.text_frame
        tf.clear()
        p = tf.paragraphs[0]
        p.text = text or ""
        p.font.name = self.TITLE_FONT if is_title else self.BODY_FONT
        p.font.size = Pt(font_size)
        p.font.bold = bold
        if color:
            p.font.color.rgb = color
        if align:
            p.alignment = align

    def _add_paragraphs(self, tf, paragraphs, font_size=11):
        tf.clear()
        for i, txt in enumerate(paragraphs):
            p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
            p.text = txt
            p.font.name = self.BODY_FONT
            p.font.size = Pt(font_size)

    def _add_bullets(self, tf, bullets, font_size=11):
        tf.clear()
        for i, bullet in enumerate(bullets):
            p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
            p.text = bullet
            p.level = 0
            p.font.name = self.BODY_FONT
            p.font.size = Pt(font_size)

    def _add_mixed_body_content(self, tf, paragraphs, bullets, font_size=11):
        """Render paragraphs and bullets in one frame for richer slide variety."""
        tf.clear()
        tf.word_wrap = True
        first = True

        for para in paragraphs or []:
            if not str(para or "").strip():
                continue
            p = tf.paragraphs[0] if first else tf.add_paragraph()
            first = False
            p.text = str(para)
            p.level = 0
            p.font.name = self.BODY_FONT
            p.font.size = Pt(font_size)
            p.font.color.rgb = self.BRAND_COLORS["company_gray"]
            p.line_spacing = 1.1
            p.space_after = Pt(8)

        for bullet in bullets or []:
            raw_bullet = str(bullet or "").strip()
            if not raw_bullet:
                continue
            p = tf.paragraphs[0] if first else tf.add_paragraph()
            first = False
            cleaned = re.sub(r"^[-*•\s]+", "", raw_bullet)
            p.text = f"- {cleaned}"
            p.level = 0
            p.font.name = self.BODY_FONT
            p.font.size = Pt(font_size)
            p.font.color.rgb = self.BRAND_COLORS["company_gray"]
            p.line_spacing = 1.0

        if first:
            p = tf.paragraphs[0]
            p.text = ""

    def _add_speaker_notes(self, slide, notes: Any):
        text = str(notes or "").strip()
        if not text:
            return
        try:
            notes_slide = slide.notes_slide
            tf = notes_slide.notes_text_frame
            tf.clear()
            tf.text = text
        except Exception:
            # Notes are an enhancement only; never block deck generation.
            return

    def _safe_visual_label(self, value: Any, width: int = 58) -> str:
        text = self._clean_text(str(value or ""))
        if not text:
            return ""
        if len(text) <= width:
            return text
        return text[: width - 1].rstrip() + "…"

    def _resolve_visual_area(self, slide_payload: Dict[str, Any], visual_plan: Dict[str, Any]) -> tuple[float, float, float, float]:
        layout_intent = str(visual_plan.get("layout_intent") or "").strip().lower()
        slide_type = str(slide_payload.get("type") or "").strip().lower()
        slide_layout = str(slide_payload.get("layout") or "").strip().lower()
        reserve_visual = bool(slide_payload.get("_reserve_visual"))

        if slide_type == "section_header":
            return (1.0, 1.8, 11.2, 3.7)
        if reserve_visual and slide_layout == "two_column":
            if "full-width" in layout_intent:
                return (0.85, 5.05, 11.85, 1.65)
            return (0.9, 5.2, 11.7, 1.5)
        if reserve_visual and (slide_type == "table" or bool(slide_payload.get("table"))):
            return (8.2, 1.6, 4.2, 4.7)
        if reserve_visual and (slide_type == "bullet_points" or not slide_layout):
            return (8.05, 1.55, 4.45, 4.8)
        if "full-width" in layout_intent:
            return (0.8, 4.45, 11.8, 2.35)
        if "left text / right exhibit" in layout_intent or slide_layout == "two_column":
            return (7.05, 1.5, 5.45, 5.25)
        # Default: compact visual area to avoid covering core text.
        return (8.2, 4.35, 4.75, 2.45)

    def _draw_box(self, slide, left: float, top: float, width: float, height: float, label: str, fill_key: str = "light_gray"):
        shape = slide.shapes.add_shape(
            MSO_AUTO_SHAPE_TYPE.ROUNDED_RECTANGLE,
            Inches(left),
            Inches(top),
            Inches(width),
            Inches(height),
        )
        shape.fill.solid()
        shape.fill.fore_color.rgb = self.BRAND_COLORS.get(fill_key, self.BRAND_COLORS["light_gray"])
        shape.line.color.rgb = self.BRAND_COLORS["company_blue"]
        shape.line.width = Pt(1)
        tf = shape.text_frame
        tf.clear()
        tf.word_wrap = True
        p = tf.paragraphs[0]
        p.text = self._safe_visual_label(label, width=72)
        p.font.name = self.BODY_FONT
        p.font.size = Pt(8.5)
        p.font.bold = True
        p.font.color.rgb = self.BRAND_COLORS["dark_blue"]
        p.alignment = PP_ALIGN.CENTER
        return shape

    def _shape_center_in(self, shape) -> tuple[float, float]:
        # EMU -> inches conversion
        return (
            (shape.left + (shape.width / 2)) / 914400.0,
            (shape.top + (shape.height / 2)) / 914400.0,
        )

    def _draw_connector(self, slide, from_shape, to_shape, label: str = ""):
        x1, y1 = self._shape_center_in(from_shape)
        x2, y2 = self._shape_center_in(to_shape)
        line = slide.shapes.add_connector(
            MSO_CONNECTOR.STRAIGHT,
            Inches(x1),
            Inches(y1),
            Inches(x2),
            Inches(y2),
        )
        line.line.color.rgb = self.BRAND_COLORS["company_dark_blue"]
        line.line.width = Pt(1.25)
        if label:
            lx = min(x1, x2) + abs(x2 - x1) / 2.0 - 0.55
            ly = min(y1, y2) + abs(y2 - y1) / 2.0 - 0.12
            t = slide.shapes.add_textbox(Inches(lx), Inches(ly), Inches(1.1), Inches(0.25))
            tf = t.text_frame
            tf.clear()
            p = tf.paragraphs[0]
            p.text = self._safe_visual_label(label, width=28)
            p.font.name = self.BODY_FONT
            p.font.size = Pt(7.5)
            p.font.color.rgb = self.BRAND_COLORS["dark_gray"]
            p.alignment = PP_ALIGN.CENTER

    def _render_timeline_visual(self, slide, area: tuple[float, float, float, float], elements: List[Dict[str, Any]]):
        left, top, width, height = area
        boxes = [e for e in elements if isinstance(e, dict) and str(e.get("type") or "").lower() == "box"]
        labels = [self._safe_visual_label(b.get("label"), 48) for b in boxes[:5]]
        labels = [x for x in labels if x]
        if not labels:
            labels = ["Trigger", "Regulatory response", "Execution"]

        y_line = top + (height * 0.58)
        start_x = left + 0.3
        end_x = left + width - 0.3
        axis = slide.shapes.add_connector(
            MSO_CONNECTOR.STRAIGHT,
            Inches(start_x),
            Inches(y_line),
            Inches(end_x),
            Inches(y_line),
        )
        axis.line.color.rgb = self.BRAND_COLORS["company_dark_blue"]
        axis.line.width = Pt(1.5)

        n = len(labels)
        for idx, label in enumerate(labels):
            ratio = idx / (n - 1) if n > 1 else 0.5
            x = start_x + (end_x - start_x) * ratio
            dot = slide.shapes.add_shape(
                MSO_AUTO_SHAPE_TYPE.OVAL,
                Inches(x - 0.08),
                Inches(y_line - 0.08),
                Inches(0.16),
                Inches(0.16),
            )
            dot.fill.solid()
            dot.fill.fore_color.rgb = self.BRAND_COLORS["company_blue"]
            dot.line.fill.background()

            label_top = top + (0.12 if idx % 2 == 0 else (height * 0.66))
            box = slide.shapes.add_textbox(Inches(x - 0.85), Inches(label_top), Inches(1.7), Inches(0.42))
            tf = box.text_frame
            tf.clear()
            tf.word_wrap = True
            p = tf.paragraphs[0]
            p.text = label
            p.font.name = self.BODY_FONT
            p.font.size = Pt(7.5)
            p.font.color.rgb = self.BRAND_COLORS["dark_blue"]
            p.alignment = PP_ALIGN.CENTER

    def _render_2x2_visual(self, slide, area: tuple[float, float, float, float], elements: List[Dict[str, Any]]):
        left, top, width, height = area
        labels = [
            self._safe_visual_label(e.get("label"), 40)
            for e in elements
            if isinstance(e, dict) and str(e.get("type") or "").lower() == "box"
        ][:4]
        while len(labels) < 4:
            labels.append("Priority")

        half_w = width / 2.0
        half_h = height / 2.0
        fills = ["light_gray", "white", "white", "light_gray"]
        idx = 0
        for r in range(2):
            for c in range(2):
                self._draw_box(
                    slide,
                    left + (c * half_w) + 0.04,
                    top + (r * half_h) + 0.04,
                    half_w - 0.08,
                    half_h - 0.08,
                    labels[idx],
                    fill_key=fills[idx],
                )
                idx += 1

        hline = slide.shapes.add_connector(
            MSO_CONNECTOR.STRAIGHT,
            Inches(left),
            Inches(top + half_h),
            Inches(left + width),
            Inches(top + half_h),
        )
        hline.line.color.rgb = self.BRAND_COLORS["company_dark_blue"]
        hline.line.width = Pt(0.75)

        vline = slide.shapes.add_connector(
            MSO_CONNECTOR.STRAIGHT,
            Inches(left + half_w),
            Inches(top),
            Inches(left + half_w),
            Inches(top + height),
        )
        vline.line.color.rgb = self.BRAND_COLORS["company_dark_blue"]
        vline.line.width = Pt(0.75)

    def _render_heatmap_visual(self, slide, area: tuple[float, float, float, float], elements: List[Dict[str, Any]]):
        left, top, width, height = area
        labels = [
            self._safe_visual_label(e.get("label"), 28)
            for e in elements
            if isinstance(e, dict) and str(e.get("type") or "").lower() == "box"
        ][:4]
        while len(labels) < 4:
            labels.append("Cluster")

        colors = [
            RGBColor(224, 242, 251),
            RGBColor(179, 229, 252),
            RGBColor(129, 212, 250),
            RGBColor(79, 195, 247),
        ]
        cell_w = width / 2.0
        cell_h = height / 2.0
        for i in range(4):
            r = i // 2
            c = i % 2
            shape = slide.shapes.add_shape(
                MSO_AUTO_SHAPE_TYPE.RECTANGLE,
                Inches(left + (c * cell_w) + 0.03),
                Inches(top + (r * cell_h) + 0.03),
                Inches(cell_w - 0.06),
                Inches(cell_h - 0.06),
            )
            shape.fill.solid()
            shape.fill.fore_color.rgb = colors[i]
            shape.line.color.rgb = self.BRAND_COLORS["white"]
            shape.line.width = Pt(0.75)
            tf = shape.text_frame
            tf.clear()
            p = tf.paragraphs[0]
            p.text = labels[i]
            p.font.name = self.BODY_FONT
            p.font.size = Pt(7.5)
            p.font.bold = True
            p.font.color.rgb = self.BRAND_COLORS["dark_blue"]
            p.alignment = PP_ALIGN.CENTER

    def _render_visual_annotations(self, slide, area: tuple[float, float, float, float], elements: List[Dict[str, Any]]):
        left, top, width, height = area
        callouts = [
            e for e in elements
            if isinstance(e, dict) and str(e.get("type") or "").lower() == "callout"
        ][:2]
        for idx, callout in enumerate(callouts):
            txt = self._safe_visual_label(callout.get("label"), 34)
            if not txt:
                continue
            cx = left + width - 1.95
            cy = top + 0.05 + (idx * 0.48)
            cbox = slide.shapes.add_shape(
                MSO_AUTO_SHAPE_TYPE.CLOUD_CALLOUT,
                Inches(cx),
                Inches(cy),
                Inches(1.85),
                Inches(0.42),
            )
            cbox.fill.solid()
            cbox.fill.fore_color.rgb = RGBColor(230, 245, 255)
            cbox.line.color.rgb = self.BRAND_COLORS["company_blue"]
            ctf = cbox.text_frame
            ctf.clear()
            cp = ctf.paragraphs[0]
            cp.text = txt
            cp.font.name = self.BODY_FONT
            cp.font.size = Pt(7)
            cp.font.color.rgb = self.BRAND_COLORS["dark_blue"]
            cp.alignment = PP_ALIGN.CENTER

        badges = [
            e for e in elements
            if isinstance(e, dict) and str(e.get("type") or "").lower() == "badge"
        ][:2]
        for idx, badge in enumerate(badges):
            txt = self._safe_visual_label(badge.get("label"), 24)
            if not txt:
                continue
            bx = left + width - 1.2
            by = top + height - 0.3 - (idx * 0.28)
            bshape = slide.shapes.add_shape(
                MSO_AUTO_SHAPE_TYPE.ROUNDED_RECTANGLE,
                Inches(bx),
                Inches(by),
                Inches(1.15),
                Inches(0.24),
            )
            bshape.fill.solid()
            bshape.fill.fore_color.rgb = self.BRAND_COLORS["company_green"]
            bshape.line.fill.background()
            btf = bshape.text_frame
            btf.clear()
            bp = btf.paragraphs[0]
            bp.text = txt
            bp.font.name = self.BODY_FONT
            bp.font.size = Pt(6.5)
            bp.font.bold = True
            bp.font.color.rgb = self.BRAND_COLORS["white"]
            bp.alignment = PP_ALIGN.CENTER

    def _render_generic_node_visual(self, slide, area: tuple[float, float, float, float], elements: List[Dict[str, Any]]):
        left, top, width, height = area
        boxes = [
            e for e in elements
            if isinstance(e, dict) and str(e.get("type") or "").lower() == "box"
        ][:6]
        if not boxes:
            return

        cols = 2 if len(boxes) <= 4 else 3
        rows = max(1, math.ceil(len(boxes) / cols))
        cell_w = width / cols
        cell_h = height / rows
        box_w = max(1.2, cell_w - 0.24)
        box_h = max(0.5, min(0.95, cell_h - 0.2))

        shape_map: Dict[str, Any] = {}
        for idx, box in enumerate(boxes):
            row = idx // cols
            col = idx % cols
            x = left + (col * cell_w) + ((cell_w - box_w) / 2.0)
            y = top + (row * cell_h) + ((cell_h - box_h) / 2.0)
            shape = self._draw_box(
                slide,
                x,
                y,
                box_w,
                box_h,
                str(box.get("label") or ""),
                fill_key="light_gray" if idx % 2 == 0 else "white",
            )
            shape_id = str(box.get("id") or f"node-{idx + 1}")
            shape_map[shape_id] = shape

        arrows = [
            e for e in elements
            if isinstance(e, dict) and str(e.get("type") or "").lower() == "arrow"
        ]
        for arrow in arrows[:8]:
            src = str(arrow.get("from") or "").strip()
            dst = str(arrow.get("to") or "").strip()
            if src in shape_map and dst in shape_map:
                self._draw_connector(
                    slide,
                    shape_map[src],
                    shape_map[dst],
                    label=str(arrow.get("label") or ""),
                )
        self._render_visual_annotations(slide, area, elements)

    def _render_process_flow_visual(self, slide, area: tuple[float, float, float, float], elements: List[Dict[str, Any]]):
        left, top, width, height = area
        boxes = [
            e for e in elements
            if isinstance(e, dict) and str(e.get("type") or "").lower() == "box"
        ][:5]
        if not boxes:
            return
        step_count = len(boxes)
        gap = 0.22
        box_w = max(1.25, (width - (gap * (step_count - 1))) / step_count)
        box_h = min(0.9, max(0.56, height * 0.45))
        y = top + (height - box_h) / 2.0
        shape_map: Dict[str, Any] = {}
        for idx, box in enumerate(boxes):
            x = left + (idx * (box_w + gap))
            shape = self._draw_box(
                slide,
                x,
                y,
                box_w,
                box_h,
                str(box.get("label") or ""),
                fill_key="light_gray" if idx % 2 == 0 else "white",
            )
            shape_map[str(box.get("id") or f"node-{idx + 1}")] = shape

        arrows = [
            e for e in elements
            if isinstance(e, dict) and str(e.get("type") or "").lower() == "arrow"
        ]
        if arrows:
            for arrow in arrows[:10]:
                src = str(arrow.get("from") or "").strip()
                dst = str(arrow.get("to") or "").strip()
                if src in shape_map and dst in shape_map:
                    self._draw_connector(slide, shape_map[src], shape_map[dst], label=str(arrow.get("label") or ""))
        else:
            for idx in range(step_count - 1):
                self._draw_connector(
                    slide,
                    shape_map[str(boxes[idx].get("id") or f"node-{idx + 1}")],
                    shape_map[str(boxes[idx + 1].get("id") or f"node-{idx + 2}")],
                    label="",
                )
        self._render_visual_annotations(slide, area, elements)

    def _render_decision_tree_visual(self, slide, area: tuple[float, float, float, float], elements: List[Dict[str, Any]]):
        left, top, width, height = area
        boxes = [
            e for e in elements
            if isinstance(e, dict) and str(e.get("type") or "").lower() == "box"
        ][:6]
        if not boxes:
            return

        shape_map: Dict[str, Any] = {}
        root_w = min(2.6, max(1.8, width * 0.28))
        root_h = 0.75
        root_x = left + (width - root_w) / 2.0
        root_y = top + 0.12
        root = self._draw_box(slide, root_x, root_y, root_w, root_h, str(boxes[0].get("label") or ""), fill_key="light_gray")
        shape_map[str(boxes[0].get("id") or "root")] = root

        second_level = boxes[1:3]
        second_shapes: List[Any] = []
        if second_level:
            y2 = top + (height * 0.42)
            w2 = min(2.3, max(1.6, width * 0.24))
            x_positions = [left + 0.3, left + width - w2 - 0.3] if len(second_level) > 1 else [left + (width - w2) / 2.0]
            for idx, box in enumerate(second_level):
                shape = self._draw_box(
                    slide,
                    x_positions[idx],
                    y2,
                    w2,
                    0.72,
                    str(box.get("label") or ""),
                    fill_key="white",
                )
                sid = str(box.get("id") or f"lvl2-{idx + 1}")
                shape_map[sid] = shape
                second_shapes.append(shape)
                self._draw_connector(slide, root, shape, label="")

        third_level = boxes[3:]
        if third_level:
            y3 = top + height - 0.92
            slot_w = width / max(1, len(third_level))
            for idx, box in enumerate(third_level):
                w3 = min(1.9, max(1.3, slot_w - 0.18))
                x3 = left + (idx * slot_w) + ((slot_w - w3) / 2.0)
                shape = self._draw_box(
                    slide,
                    x3,
                    y3,
                    w3,
                    0.72,
                    str(box.get("label") or ""),
                    fill_key="light_gray" if idx % 2 == 0 else "white",
                )
                sid = str(box.get("id") or f"lvl3-{idx + 1}")
                shape_map[sid] = shape
                if second_shapes:
                    parent = second_shapes[min(idx, len(second_shapes) - 1)]
                    self._draw_connector(slide, parent, shape, label="")
                else:
                    self._draw_connector(slide, root, shape, label="")

        arrows = [
            e for e in elements
            if isinstance(e, dict) and str(e.get("type") or "").lower() == "arrow"
        ]
        for arrow in arrows[:10]:
            src = str(arrow.get("from") or "").strip()
            dst = str(arrow.get("to") or "").strip()
            if src in shape_map and dst in shape_map:
                self._draw_connector(slide, shape_map[src], shape_map[dst], label=str(arrow.get("label") or ""))
        self._render_visual_annotations(slide, area, elements)

    def _render_swimlane_visual(self, slide, area: tuple[float, float, float, float], elements: List[Dict[str, Any]]):
        left, top, width, height = area
        labels = [
            self._safe_visual_label(e.get("label"), 64)
            for e in elements
            if isinstance(e, dict) and str(e.get("type") or "").lower() == "box"
        ][:5]
        labels = [x for x in labels if x]
        if not labels:
            return

        lane_h = height / len(labels)
        lane_shapes: List[Any] = []
        for idx, label in enumerate(labels):
            y = top + (idx * lane_h) + 0.02
            lane = slide.shapes.add_shape(
                MSO_AUTO_SHAPE_TYPE.RECTANGLE,
                Inches(left),
                Inches(y),
                Inches(width),
                Inches(max(0.5, lane_h - 0.04)),
            )
            lane.fill.solid()
            lane.fill.fore_color.rgb = self.BRAND_COLORS["light_gray"] if idx % 2 == 0 else RGBColor(252, 252, 252)
            lane.line.color.rgb = self.BRAND_COLORS["white"]
            tf = lane.text_frame
            tf.clear()
            p = tf.paragraphs[0]
            p.text = label
            p.font.name = self.BODY_FONT
            p.font.size = Pt(8)
            p.font.bold = True
            p.font.color.rgb = self.BRAND_COLORS["dark_blue"]
            lane_shapes.append(lane)

        for idx in range(len(lane_shapes) - 1):
            self._draw_connector(slide, lane_shapes[idx], lane_shapes[idx + 1], label="")
        self._render_visual_annotations(slide, area, elements)

    def _render_stakeholder_map_visual(self, slide, area: tuple[float, float, float, float], elements: List[Dict[str, Any]]):
        left, top, width, height = area
        boxes = [
            e for e in elements
            if isinstance(e, dict) and str(e.get("type") or "").lower() == "box"
        ][:6]
        if not boxes:
            return

        shape_map: Dict[str, Any] = {}
        center = boxes[0]
        center_shape = self._draw_box(
            slide,
            left + (width - 2.5) / 2.0,
            top + (height - 0.8) / 2.0,
            2.5,
            0.8,
            str(center.get("label") or ""),
            fill_key="light_gray",
        )
        center_id = str(center.get("id") or "center")
        shape_map[center_id] = center_shape

        orbit = boxes[1:]
        positions = [
            (left + 0.1, top + 0.05),
            (left + width - 2.25, top + 0.05),
            (left + 0.1, top + height - 0.85),
            (left + width - 2.25, top + height - 0.85),
            (left + (width - 2.25) / 2.0, top + 0.02),
        ]
        for idx, box in enumerate(orbit[:5]):
            x, y = positions[idx]
            shape = self._draw_box(
                slide,
                x,
                y,
                2.15,
                0.72,
                str(box.get("label") or ""),
                fill_key="white",
            )
            sid = str(box.get("id") or f"stakeholder-{idx + 1}")
            shape_map[sid] = shape
            self._draw_connector(slide, center_shape, shape, label="")

        arrows = [
            e for e in elements
            if isinstance(e, dict) and str(e.get("type") or "").lower() == "arrow"
        ]
        for arrow in arrows[:10]:
            src = str(arrow.get("from") or "").strip()
            dst = str(arrow.get("to") or "").strip()
            if src in shape_map and dst in shape_map:
                self._draw_connector(slide, shape_map[src], shape_map[dst], label=str(arrow.get("label") or ""))
        self._render_visual_annotations(slide, area, elements)

    def _render_waterfall_visual(self, slide, area: tuple[float, float, float, float], elements: List[Dict[str, Any]]):
        left, top, width, height = area
        labels = [
            self._safe_visual_label(e.get("label"), 26)
            for e in elements
            if isinstance(e, dict) and str(e.get("type") or "").lower() == "box"
        ][:6]
        labels = [x for x in labels if x]
        if not labels:
            labels = ["Base", "Adjustment 1", "Adjustment 2", "Outcome"]

        baseline_y = top + height - 0.35
        base_line = slide.shapes.add_connector(
            MSO_CONNECTOR.STRAIGHT,
            Inches(left + 0.1),
            Inches(baseline_y),
            Inches(left + width - 0.1),
            Inches(baseline_y),
        )
        base_line.line.color.rgb = self.BRAND_COLORS["dark_blue"]
        base_line.line.width = Pt(1.0)

        slot_w = width / len(labels)
        for idx, label in enumerate(labels):
            x = left + (idx * slot_w) + 0.12
            bar_w = max(0.55, slot_w - 0.24)
            bar_h = max(0.55, min(height - 0.9, 0.7 + (0.22 * ((idx % 3) + 1))))
            y = baseline_y - bar_h
            bar = slide.shapes.add_shape(
                MSO_AUTO_SHAPE_TYPE.RECTANGLE,
                Inches(x),
                Inches(y),
                Inches(bar_w),
                Inches(bar_h),
            )
            bar.fill.solid()
            bar.fill.fore_color.rgb = self.BRAND_COLORS["company_blue"] if idx % 2 == 0 else RGBColor(140, 198, 63)
            bar.line.fill.background()
            label_box = slide.shapes.add_textbox(Inches(x - 0.05), Inches(baseline_y + 0.02), Inches(bar_w + 0.1), Inches(0.33))
            ltf = label_box.text_frame
            ltf.clear()
            lp = ltf.paragraphs[0]
            lp.text = label
            lp.font.name = self.BODY_FONT
            lp.font.size = Pt(7)
            lp.font.color.rgb = self.BRAND_COLORS["dark_blue"]
            lp.alignment = PP_ALIGN.CENTER
        self._render_visual_annotations(slide, area, elements)

    def _render_data_model_visual(self, slide, area: tuple[float, float, float, float], elements: List[Dict[str, Any]]):
        left, top, width, height = area
        boxes = [
            e for e in elements
            if isinstance(e, dict) and str(e.get("type") or "").lower() == "box"
        ][:6]
        if not boxes:
            return

        cols = 3
        col_w = width / cols
        col_labels = ["Inputs", "Computation", "Outputs"]
        for idx, hdr in enumerate(col_labels):
            h = slide.shapes.add_textbox(
                Inches(left + (idx * col_w) + 0.04),
                Inches(top),
                Inches(col_w - 0.08),
                Inches(0.25),
            )
            htf = h.text_frame
            htf.clear()
            hp = htf.paragraphs[0]
            hp.text = hdr
            hp.font.name = self.BODY_FONT
            hp.font.size = Pt(8)
            hp.font.bold = True
            hp.font.color.rgb = self.BRAND_COLORS["company_dark_blue"]
            hp.alignment = PP_ALIGN.CENTER

        box_h = 0.72
        shape_map: Dict[str, Any] = {}
        for idx, box in enumerate(boxes):
            col = min(2, idx % 3)
            row = idx // 3
            x = left + (col * col_w) + 0.1
            y = top + 0.32 + (row * (box_h + 0.14))
            shape = self._draw_box(
                slide,
                x,
                y,
                col_w - 0.2,
                box_h,
                str(box.get("label") or ""),
                fill_key="light_gray" if col == 1 else "white",
            )
            shape_map[str(box.get("id") or f"node-{idx + 1}")] = shape

        arrows = [
            e for e in elements
            if isinstance(e, dict) and str(e.get("type") or "").lower() == "arrow"
        ]
        for arrow in arrows[:10]:
            src = str(arrow.get("from") or "").strip()
            dst = str(arrow.get("to") or "").strip()
            if src in shape_map and dst in shape_map:
                self._draw_connector(slide, shape_map[src], shape_map[dst], label=str(arrow.get("label") or ""))
        self._render_visual_annotations(slide, area, elements)

    def _render_annotated_chart_visual(self, slide, area: tuple[float, float, float, float], elements: List[Dict[str, Any]]):
        left, top, width, height = area
        labels = [
            self._safe_visual_label(e.get("label"), 24)
            for e in elements
            if isinstance(e, dict) and str(e.get("type") or "").lower() == "box"
        ][:5]
        labels = [x for x in labels if x]
        if not labels:
            labels = ["Top item", "Cluster", "Spread", "Tail"]

        chart_top = top + 0.18
        chart_height = max(1.4, height - 0.62)
        base_y = chart_top + chart_height
        axis = slide.shapes.add_connector(
            MSO_CONNECTOR.STRAIGHT,
            Inches(left + 0.05),
            Inches(base_y),
            Inches(left + width - 0.05),
            Inches(base_y),
        )
        axis.line.color.rgb = self.BRAND_COLORS["dark_blue"]
        axis.line.width = Pt(1.0)

        bar_vals = [0.88, 0.72, 0.61, 0.49, 0.42]
        slot_w = width / len(labels)
        for idx, label in enumerate(labels):
            val = bar_vals[idx % len(bar_vals)]
            bar_w = max(0.46, slot_w - 0.22)
            bar_h = max(0.45, chart_height * val)
            x = left + (idx * slot_w) + ((slot_w - bar_w) / 2.0)
            y = base_y - bar_h
            bar = slide.shapes.add_shape(
                MSO_AUTO_SHAPE_TYPE.RECTANGLE,
                Inches(x),
                Inches(y),
                Inches(bar_w),
                Inches(bar_h),
            )
            bar.fill.solid()
            bar.fill.fore_color.rgb = self.BRAND_COLORS["company_blue"] if idx == 0 else RGBColor(168, 214, 238)
            bar.line.fill.background()
            lbl = slide.shapes.add_textbox(Inches(x - 0.04), Inches(base_y + 0.03), Inches(bar_w + 0.08), Inches(0.3))
            ltf = lbl.text_frame
            ltf.clear()
            lp = ltf.paragraphs[0]
            lp.text = label
            lp.font.name = self.BODY_FONT
            lp.font.size = Pt(7)
            lp.font.color.rgb = self.BRAND_COLORS["dark_blue"]
            lp.alignment = PP_ALIGN.CENTER
        self._render_visual_annotations(slide, area, elements)

    def _render_visual_plan(self, slide, slide_payload: Dict[str, Any], visual_plan: Any):
        if not isinstance(visual_plan, dict):
            return
        exhibit_type = str(visual_plan.get("exhibit_type") or "").strip()
        elements = visual_plan.get("elements")
        if not exhibit_type or not isinstance(elements, list) or not elements:
            return
        area = self._resolve_visual_area(slide_payload, visual_plan)
        normalized = exhibit_type.strip().lower()
        if normalized in {"timeline"}:
            self._render_timeline_visual(slide, area, elements)
            return
        if normalized in {"2x2matrix", "2x2 matrix"}:
            self._render_2x2_visual(slide, area, elements)
            return
        if normalized in {"heatmaptable", "heatmap table"}:
            self._render_heatmap_visual(slide, area, elements)
            return
        if normalized in {"processflow", "process flow"}:
            self._render_process_flow_visual(slide, area, elements)
            return
        if normalized in {"decisiontree", "decision tree"}:
            self._render_decision_tree_visual(slide, area, elements)
            return
        if normalized in {"swimlane"}:
            self._render_swimlane_visual(slide, area, elements)
            return
        if normalized in {"stakeholdermap", "stakeholder map"}:
            self._render_stakeholder_map_visual(slide, area, elements)
            return
        if normalized in {"waterfall"}:
            self._render_waterfall_visual(slide, area, elements)
            return
        if normalized in {"datamodelmap", "data model map"}:
            self._render_data_model_visual(slide, area, elements)
            return
        if normalized in {"annotatedchart", "annotated chart"}:
            self._render_annotated_chart_visual(slide, area, elements)
            return
        # Generic fallback for unknown exhibit types.
        self._render_generic_node_visual(slide, area, elements)

    def _apply_slide_enrichment(self, slide, slide_payload: Dict[str, Any], speaker_notes: Any, visual_plan: Any):
        self._add_speaker_notes(slide, speaker_notes)
        self._render_visual_plan(slide, slide_payload, visual_plan)

    # ----------------------------------------------------------------------
    # SLIDE TYPES
    # ----------------------------------------------------------------------
    def _add_cover_slide(self, title, subtitle):
        # Use blank layout and clear any template placeholders to avoid dark boxes in previews
        try:
            slide = self.prs.slides.add_slide(self.prs.slide_layouts[self.LAYOUT_BLANK])
        except:
            slide = self.prs.slides.add_slide(self.prs.slide_layouts[0])
        self._clear_layout_shapes(slide)

        # Background image (template cover preferred)
        if self.template_cover_bg.exists():
            self._add_background_image(slide, self.template_cover_bg, full_slide=True)
        elif self.asset_cover_bg.exists():
            self._add_background_image(slide, self.asset_cover_bg, full_slide=True)
        else:
            background = slide.background
            fill = background.fill
            fill.solid()
            fill.fore_color.rgb = self.BRAND_COLORS["company_dark_blue"]

        # Cover logo placement (white logo on dark background)
        if self.logo_white_path and self.logo_white_path.exists():
            self._add_logo_emu(
                slide, self.logo_white_path, 10694149, 283655, 1234800, 518400, as_background=True
            )
        elif self.template_cover_logo.exists():
            self._add_logo_emu(
                slide, self.template_cover_logo, 10694149, 283655, 1234800, 518400, as_background=True
            )
        elif self.logo_path and self.logo_path.exists():
            self._add_logo_emu(
                slide, self.logo_path, 10694149, 283655, 1234800, 518400, as_background=True
            )
        
        # Add title text box (white text for contrast)
        title_box = slide.shapes.add_textbox(Inches(6.9), Inches(5.1), Inches(6.0), Inches(0.9))
        tf = title_box.text_frame
        p = tf.paragraphs[0]
        p.text = title or ""
        p.font.name = self.TITLE_FONT
        p.font.size = Pt(26)
        p.font.bold = True
        p.font.color.rgb = self.BRAND_COLORS["white"]
        self._fit_text_frame(
            title_box.text_frame, max_size=26, bold=True, font_family=self.TITLE_FONT
        )
        
        # Add subtitle text box
        sub_box = slide.shapes.add_textbox(Inches(6.9), Inches(6.05), Inches(6.0), Inches(0.5))
        tf = sub_box.text_frame
        p = tf.paragraphs[0]
        p.text = subtitle or ""
        p.font.name = self.BODY_FONT
        p.font.size = Pt(11)
        p.font.color.rgb = self.BRAND_COLORS["white"]
        
        # Add tagline at bottom left (Company style)
        tagline_box = slide.shapes.add_textbox(Inches(0.5), Inches(6.5), Inches(5), Inches(0.6))
        tf = tagline_box.text_frame
        p = tf.paragraphs[0]
        p.text = "YOUR TRUSTED ADVISOR"
        p.font.name = self.BODY_FONT
        p.font.size = Pt(10)
        p.font.bold = True
        p.font.color.rgb = self.BRAND_COLORS["company_green"]
        p2 = tf.add_paragraph()
        p2.text = "RESEARCH | REVIEW | DRAFTING"
        p2.font.name = self.BODY_FONT
        p2.font.size = Pt(9)
        p2.font.color.rgb = self.BRAND_COLORS["white"]

        self._add_footer(slide)

    def _add_closing_slide(self, title: str, subtitle: str):
        try:
            slide = self.prs.slides.add_slide(self.prs.slide_layouts[self.LAYOUT_TITLE])
        except:
            slide = self.prs.slides.add_slide(self.prs.slide_layouts[0])

        self._clear_layout_shapes(slide)

        # Solid dark blue background (no closing image)
        background = slide.background
        fill = background.fill
        fill.solid()
        fill.fore_color.rgb = self.BRAND_COLORS["company_dark_blue"]

        # Closing right-side image (template)
        if self.template_closing_right.exists():
            self._add_logo_emu(slide, self.template_closing_right, 8245689, 1308992, 3470240, 2120008)
        # White logo for dark closing slide
        if self.logo_white_path and self.logo_white_path.exists():
            self._add_logo_emu(
                slide, self.logo_white_path, 10773671, 211644, 1098000, 573009, as_background=True
            )
        elif self.asset_logo_white.exists():
            self._add_logo_emu(
                slide, self.asset_logo_white, 10773671, 211644, 1098000, 573009, as_background=True
            )

        self._add_blue_pixels(slide)

        thank_box = slide.shapes.add_textbox(Inches(0.8), Inches(2.4), Inches(10.8), Inches(1.2))
        tf = thank_box.text_frame
        p = tf.paragraphs[0]
        p.text = "About Company"
        p.font.name = self.TITLE_FONT
        p.font.size = Pt(28)
        p.font.bold = True
        p.font.color.rgb = self.BRAND_COLORS["white"]
        self._fit_text_frame(
            thank_box.text_frame, max_size=28, bold=True, font_family=self.TITLE_FONT
        )

        title_box = slide.shapes.add_textbox(Inches(0.8), Inches(3.6), Inches(6.8), Inches(1.2))
        tf = title_box.text_frame
        p = tf.paragraphs[0]
        p.text = (
            "Company is a professional services firm."
        )
        p.font.name = self.BODY_FONT
        p.font.size = Pt(12)
        p.font.color.rgb = self.BRAND_COLORS["white"]

        sub_box = slide.shapes.add_textbox(Inches(0.8), Inches(5.0), Inches(6.8), Inches(1.0))
        tf = sub_box.text_frame
        p = tf.paragraphs[0]
        p.text = (
            "For more information, please contact your Company advisor."
        )
        p.font.name = self.BODY_FONT
        p.font.size = Pt(11)
        p.font.color.rgb = self.BRAND_COLORS["white"]

        self._add_footer(slide)

    def _add_section_header(self, title):
        # Use blank layout and clear any template placeholders to avoid dark boxes in previews
        try:
            slide = self.prs.slides.add_slide(self.prs.slide_layouts[self.LAYOUT_BLANK])
        except:
            slide = self.prs.slides.add_slide(self.prs.slide_layouts[2])
        self._clear_layout_shapes(slide)
        
        # Section background (template preferred)
        if self.template_section_bg.exists():
            self._add_background_image(slide, self.template_section_bg, full_slide=True)
        else:
            background = slide.background
            fill = background.fill
            fill.solid()
            fill.fore_color.rgb = self.BRAND_COLORS["company_blue"]

        if self.logo_white_path and self.logo_white_path.exists():
            self._add_logo_emu(
                slide, self.logo_white_path, 10773671, 211644, 1098000, 573009, as_background=True
            )
        elif self.template_section_logo.exists():
            self._add_logo_emu(
                slide, self.template_section_logo, 10773671, 211644, 1098000, 573009, as_background=True
            )
        elif self.logo_path and self.logo_path.exists():
            self._add_logo_emu(
                slide, self.logo_path, 10773671, 211644, 1098000, 573009, as_background=True
            )
        
        # Add title (white text for contrast)
        # Centered vertically (Slide height 7.5 / 2 = 3.75. Box height 1. Top at 3.25)
        title_box = slide.shapes.add_textbox(Inches(0.8), Inches(3.25), Inches(11.5), Inches(1))
        tf = title_box.text_frame
        p = tf.paragraphs[0]
        p.text = title or ""
        p.font.name = self.TITLE_FONT
        p.font.size = Pt(36)  # Increased from 28 for section headers
        p.font.bold = True
        p.font.color.rgb = self.BRAND_COLORS["white"]
        self._fit_text_frame(
            title_box.text_frame, max_size=36, bold=True, font_family=self.TITLE_FONT
        )

        self._add_footer(slide)

    def _add_single_column_slide(
        self, title, content, bullets, reserve_visual: bool = False
    ):
        # Use blank layout to avoid template background artifacts
        try:
            slide = self.prs.slides.add_slide(self.prs.slide_layouts[self.LAYOUT_BLANK])
        except:
            slide = self.prs.slides.add_slide(self.prs.slide_layouts[1])

        self._clear_layout_shapes(slide)

        background = slide.background
        fill = background.fill
        fill.solid()
        fill.fore_color.rgb = self.BRAND_COLORS["white"]

        # Left-side image (template content)
        left_img = self._get_random_background(self.template_content_left)
        has_side_image = False
        if left_img:
            self._add_background_image(
                slide, left_img, full_slide=False, left_side=True, width_ratio=0.29
            )
            has_side_image = True

        # Add black logo on white slides
        self._add_logo(slide, "top_right")

        # Add Company blue accent bar at top
        accent_bar = slide.shapes.add_shape(
            1,  # Rectangle
            Inches(0), Inches(0), Inches(13.333), Inches(0.15)
        )
        accent_bar.fill.solid()
        accent_bar.fill.fore_color.rgb = self.BRAND_COLORS["company_blue"]
        accent_bar.line.fill.background()

        # Determine layout coordinates based on side image presence
        left_margin, content_width = self._get_content_bounds(
            has_side_image=has_side_image, reserve_logo_zone=True
        )

        # Add title
        title_box = slide.shapes.add_textbox(
            left_margin,
            self.SIDE_IMAGE_TITLE_TOP,
            content_width,
            self.SIDE_IMAGE_TITLE_HEIGHT,
        )
        tf = title_box.text_frame
        p = tf.paragraphs[0]
        p.text = title or ""
        p.font.name = self.TITLE_FONT
        p.font.size = Pt(28)
        p.font.bold = True
        p.font.color.rgb = self.BRAND_COLORS["company_dark_blue"]
        title_max_size = self._compute_title_font_size(title or "", has_side_image)
        self._fit_text_frame(
            title_box.text_frame,
            max_size=title_max_size,
            bold=True,
            font_family=self.TITLE_FONT,
            min_size=14 if has_side_image else 16,
        )

        # Add content/bullets
        content_box = slide.shapes.add_textbox(
            left_margin,
            self.SIDE_IMAGE_BODY_TOP,
            content_width,
            self.SIDE_IMAGE_BODY_HEIGHT,
        )
        tf = content_box.text_frame
        tf.word_wrap = True
        tf.margin_left = Inches(0.05)
        tf.margin_right = Inches(0.05)

        body_items = [*(content or []), *(bullets or [])]
        body_size = self._compute_body_font_size(body_items, default_size=11)

        self._add_mixed_body_content(tf, content or [], bullets or [], font_size=body_size)

        self._fit_text_frame(
            content_box.text_frame,
            max_size=body_size,
            font_family=self.BODY_FONT,
            min_size=7,
        )

        self._add_footer(slide)
        self._add_watermark(slide)

    def _add_two_column_slide(self, title, bullets, content, reserve_visual: bool = False):
        # Use blank layout for Company style
        try:
            slide = self.prs.slides.add_slide(self.prs.slide_layouts[self.LAYOUT_BLANK])
        except:
            slide = self.prs.slides.add_slide(self.prs.slide_layouts[3])

        self._clear_layout_shapes(slide)

        background = slide.background
        fill = background.fill
        fill.solid()
        fill.fore_color.rgb = self.BRAND_COLORS["white"]

        # Add Company logo
        self._add_logo(slide, "top_right")

        # Add title
        title_left, title_width = self._get_content_bounds(
            has_side_image=False, reserve_logo_zone=True
        )
        title_box = slide.shapes.add_textbox(title_left, Inches(0.5), title_width, Inches(0.9))
        tf = title_box.text_frame
        p = tf.paragraphs[0]
        p.text = title or ""
        p.font.name = self.TITLE_FONT
        p.font.size = Pt(28)
        p.font.bold = True
        p.font.color.rgb = self.BRAND_COLORS["company_blue"]
        self._fit_text_frame(
            title_box.text_frame,
            max_size=self._compute_title_font_size(title or "", False),
            bold=True,
            font_family=self.TITLE_FONT,
            min_size=16,
        )

        # Left/right columns are computed from the safe content area to avoid overflow.
        total_gap = Inches(0.4)
        col_width = (title_width - total_gap) / 2
        left_box = slide.shapes.add_textbox(title_left, Inches(1.5), col_width, Inches(5.0))
        tf = left_box.text_frame
        tf.word_wrap = True
        tf.margin_left = Inches(0.05)
        tf.margin_right = Inches(0.05)
        left_size = self._compute_body_font_size(bullets or [], default_size=11)
        if bullets:
            for i, bullet in enumerate(bullets):
                p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
                p.text = f"- {bullet}"
                p.font.name = self.BODY_FONT
                p.font.size = Pt(left_size)
                p.font.color.rgb = self.BRAND_COLORS["company_gray"]
                p.line_spacing = 1.0
        self._fit_text_frame(
            left_box.text_frame,
            max_size=left_size,
            font_family=self.BODY_FONT,
            min_size=7,
        )

        right_left = title_left + col_width + total_gap
        right_box = slide.shapes.add_textbox(right_left, Inches(1.5), col_width, Inches(5.0))
        tf = right_box.text_frame
        tf.word_wrap = True
        tf.margin_left = Inches(0.05)
        tf.margin_right = Inches(0.05)
        right_size = self._compute_body_font_size(content or [], default_size=11)
        if content:
            for i, txt in enumerate(content):
                p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
                p.text = txt
                p.font.name = self.BODY_FONT
                p.font.size = Pt(right_size)
                p.font.color.rgb = self.BRAND_COLORS["company_gray"]
                p.line_spacing = 1.0
        self._fit_text_frame(
            right_box.text_frame,
            max_size=right_size,
            font_family=self.BODY_FONT,
            min_size=7,
        )

        self._add_footer(slide)
        self._add_watermark(slide)

    def _add_table_slide(
        self,
        title,
        table_def,
        content: Optional[List[str]] = None,
        bullets: Optional[List[str]] = None,
    ):
        # Use blank layout for Company style with side image
        try:
            slide = self.prs.slides.add_slide(self.prs.slide_layouts[self.LAYOUT_BLANK])
        except:
            slide = self.prs.slides.add_slide(self.prs.slide_layouts[1])

        self._clear_layout_shapes(slide)

        background = slide.background
        fill = background.fill
        fill.solid()
        fill.fore_color.rgb = self.BRAND_COLORS["white"]

        # Left-side image (template content)
        left_img = self._get_random_background(self.template_content_left)
        has_side_image = False
        if left_img:
            self._add_background_image(slide, left_img, full_slide=False, left_side=True, width_ratio=0.29)
            has_side_image = True

        # Add black logo on white slides
        self._add_logo(slide, "top_right")
        
        # Determine layout coordinates
        left_margin, content_width = self._get_content_bounds(
            has_side_image=has_side_image, reserve_logo_zone=True
        )

        # Add title
        title_box = slide.shapes.add_textbox(
            left_margin,
            self.SIDE_IMAGE_TITLE_TOP,
            content_width,
            self.SIDE_IMAGE_TITLE_HEIGHT,
        )
        tf = title_box.text_frame
        p = tf.paragraphs[0]
        p.text = title or ""
        p.font.name = self.TITLE_FONT
        p.font.size = Pt(28)
        p.font.bold = True
        p.font.color.rgb = self.BRAND_COLORS["company_blue"]
        title_max_size = self._compute_title_font_size(title or "", has_side_image)
        self._fit_text_frame(
            title_box.text_frame,
            max_size=title_max_size,
            bold=True,
            font_family=self.TITLE_FONT,
            min_size=14 if has_side_image else 16,
        )

        normalized = self._normalize_table_def(table_def, content=content, bullets=bullets)
        if not normalized:
            fallback_lines = (bullets or []) or (content or []) or ["No table data available."]
            content_box = slide.shapes.add_textbox(
                left_margin,
                self.SIDE_IMAGE_BODY_TOP,
                content_width,
                self.SIDE_IMAGE_BODY_HEIGHT,
            )
            self._add_bullets(content_box.text_frame, fallback_lines[:8], font_size=11)
            self._add_footer(slide)
            self._add_watermark(slide)
            return

        columns = normalized.get("columns", [])
        rows = normalized.get("rows", [])
        n_cols = len(columns)
        n_rows = 1 + len(rows)
        if n_cols == 0:
            content_box = slide.shapes.add_textbox(
                left_margin,
                self.SIDE_IMAGE_BODY_TOP,
                content_width,
                self.SIDE_IMAGE_BODY_HEIGHT,
            )
            self._add_bullets(content_box.text_frame, ["No table data available."], font_size=11)
            self._add_footer(slide)
            self._add_watermark(slide)
            return

        # Position table within safe content area
        left = left_margin
        top = Inches(1.55)
        width = content_width
        max_height = Inches(4.9)
        desired_height = Inches(0.75 + (0.34 * n_rows))
        height = desired_height if desired_height < max_height else max_height

        table_shape = slide.shapes.add_table(n_rows, n_cols, left, top, width, height)
        table = table_shape.table

        # Dynamic column widths based on content density.
        col_weights: List[int] = []
        for c_idx, header in enumerate(columns):
            max_len = len(str(header or ""))
            for row_vals in rows:
                if c_idx < len(row_vals):
                    max_len = max(max_len, len(str(row_vals[c_idx] or "")))
            col_weights.append(max(8, min(max_len, 50)))

        total_weight = sum(col_weights) or 1
        for c_idx in range(n_cols):
            ratio = col_weights[c_idx] / total_weight
            table.columns[c_idx].width = Emu(int(width * ratio))

        font_size = 11
        if n_rows >= 12 or n_cols >= 6:
            font_size = 10
        if n_rows >= 16 or n_cols >= 8:
            font_size = 9
        if n_rows >= 22:
            font_size = 8

        # Detect mostly-numeric columns to right-align values.
        numeric_columns = set()
        for c_idx in range(n_cols):
            values = [row_vals[c_idx] for row_vals in rows if c_idx < len(row_vals)]
            if not values:
                continue
            numeric_ratio = sum(1 for v in values if self._to_float(v) is not None) / len(values)
            if numeric_ratio >= 0.7:
                numeric_columns.add(c_idx)

        for c, header in enumerate(columns):
            cell = table.cell(0, c)
            cell.text = header
            cell.fill.solid()
            cell.fill.fore_color.rgb = self.BRAND_COLORS["company_dark_blue"]
            cell.text_frame.word_wrap = True
            p = cell.text_frame.paragraphs[0]
            p.font.bold = True
            p.font.name = self.BODY_FONT
            p.font.color.rgb = self.BRAND_COLORS["white"]
            p.font.size = Pt(font_size)
            p.alignment = PP_ALIGN.RIGHT if c in numeric_columns else PP_ALIGN.LEFT

        for r_idx, row_vals in enumerate(rows, start=1):
            for c_idx, val in enumerate(row_vals):
                cell = table.cell(r_idx, c_idx)
                cell.text = str(val)
                cell.text_frame.word_wrap = True
                cell.fill.solid()
                cell.fill.fore_color.rgb = (
                    RGBColor(250, 250, 250)
                    if r_idx % 2 == 0
                    else self.BRAND_COLORS["white"]
                )
                p = cell.text_frame.paragraphs[0]
                p.font.name = self.BODY_FONT
                p.font.size = Pt(font_size)
                p.font.color.rgb = self.BRAND_COLORS["company_gray"]
                p.alignment = PP_ALIGN.RIGHT if c_idx in numeric_columns else PP_ALIGN.LEFT

        self._add_footer(slide)
        self._add_watermark(slide)

    def _chart_type_from_string(self, chart_type_str: str):
        key = (chart_type_str or "bar").lower().strip()
        if key in {"pie"}:
            return XL_CHART_TYPE.PIE
        if key in {"doughnut", "donut"}:
            return XL_CHART_TYPE.DOUGHNUT
        if key in {"line"}:
            return XL_CHART_TYPE.LINE_MARKERS
        if key in {"area"}:
            return XL_CHART_TYPE.AREA
        if key in {"bar_horizontal", "hbar"}:
            return XL_CHART_TYPE.BAR_CLUSTERED
        return XL_CHART_TYPE.COLUMN_CLUSTERED

    def _add_chart_slide(
        self,
        title,
        chart_def,
        content: Optional[List[str]] = None,
        bullets: Optional[List[str]] = None,
    ):
        try:
            slide = self.prs.slides.add_slide(self.prs.slide_layouts[self.LAYOUT_BLANK])
        except:
            slide = self.prs.slides.add_slide(self.prs.slide_layouts[self.LAYOUT_TITLE_AND_CONTENT])

        self._clear_layout_shapes(slide)

        background = slide.background
        fill = background.fill
        fill.solid()
        fill.fore_color.rgb = self.BRAND_COLORS["white"]

        # Add black logo on white slides
        self._add_logo(slide, "top_right")
        title_left, title_width = self._get_content_bounds(
            has_side_image=False, reserve_logo_zone=True
        )
        title_box = slide.shapes.add_textbox(title_left, Inches(0.5), title_width, Inches(0.9))
        tf = title_box.text_frame
        p = tf.paragraphs[0]
        p.text = title or ""
        p.font.name = self.TITLE_FONT
        p.font.bold = True
        p.font.color.rgb = self.BRAND_COLORS["dark_blue"]
        self._fit_text_frame(
            title_box.text_frame,
            max_size=self._compute_title_font_size(title or "", False),
            bold=True,
            font_family=self.TITLE_FONT,
            min_size=16,
        )

        normalized = self._normalize_chart_def(chart_def, content=content, bullets=bullets)
        if not normalized:
            content_box = slide.shapes.add_textbox(
                title_left,
                Inches(1.7),
                title_width,
                Inches(4.4),
            )
            fallback_lines = (bullets or []) or (content or []) or ["No chart data available."]
            self._add_bullets(content_box.text_frame, fallback_lines[:8], font_size=11)
            self._add_footer(slide)
            self._add_watermark(slide)
            return

        chart_type = self._chart_type_from_string(normalized["type"])
        chart_data = CategoryChartData()
        chart_data.categories = normalized["categories"]
        for series in normalized["series"]:
            chart_data.add_series(series["name"], series["values"])

        x = title_left
        y = Inches(1.7)
        cx = title_width
        cy = Inches(4.4)

        chart_shape = slide.shapes.add_chart(chart_type, x, y, cx, cy, chart_data)
        chart = chart_shape.chart
        chart.has_legend = normalized["show_legend"]
        if chart.has_legend:
            chart.legend.position = XL_LEGEND_POSITION.RIGHT
            chart.legend.include_in_layout = False
            try:
                chart.legend.font.name = self.BODY_FONT
                chart.legend.font.size = Pt(10)
            except Exception:
                pass

        palette = self._palette_from_name(normalized["palette"], len(normalized["series"]))
        for idx, series in enumerate(chart.series):
            color = palette[idx % len(palette)]
            try:
                series.format.fill.solid()
                series.format.fill.fore_color.rgb = color
            except Exception:
                pass
            try:
                series.format.line.color.rgb = color
            except Exception:
                pass

        try:
            plot = chart.plots[0]
            plot.has_data_labels = normalized["show_data_labels"]
            if plot.has_data_labels:
                plot.data_labels.number_format = normalized["number_format"]
                plot.data_labels.font.name = self.BODY_FONT
                plot.data_labels.font.size = Pt(9)
        except Exception:
            pass

        try:
            if hasattr(chart, "category_axis"):
                cat_axis = chart.category_axis
                cat_axis.has_title = bool(normalized.get("x_axis_title"))
                if cat_axis.has_title and normalized.get("x_axis_title"):
                    cat_axis.axis_title.text_frame.text = str(normalized.get("x_axis_title"))
                cat_axis.tick_labels.font.name = self.BODY_FONT
                cat_axis.tick_labels.font.size = Pt(10)
        except Exception:
            pass

        try:
            if hasattr(chart, "value_axis"):
                val_axis = chart.value_axis
                val_axis.has_title = bool(normalized.get("y_axis_title"))
                if val_axis.has_title and normalized.get("y_axis_title"):
                    val_axis.axis_title.text_frame.text = str(normalized.get("y_axis_title"))
                val_axis.tick_labels.font.name = self.BODY_FONT
                val_axis.tick_labels.font.size = Pt(10)
                val_axis.tick_labels.number_format = normalized["number_format"]
                val_axis.has_major_gridlines = True
        except Exception:
            pass

        self._add_footer(slide)
        self._add_watermark(slide)

    def _add_image_slide(self, title, images):
        try:
            slide = self.prs.slides.add_slide(self.prs.slide_layouts[self.LAYOUT_BLANK])
        except:
            slide = self.prs.slides.add_slide(self.prs.slide_layouts[self.LAYOUT_TITLE_AND_CONTENT])

        self._clear_layout_shapes(slide)

        background = slide.background
        fill = background.fill
        fill.solid()
        fill.fore_color.rgb = self.BRAND_COLORS["white"]

        if self.template_collab_bg.exists():
            self._add_background_image(slide, self.template_collab_bg, full_slide=True)
        # Add black logo on white slides (if background is light)
        self._add_logo(slide, "top_right")
        title_left, title_width = self._get_content_bounds(
            has_side_image=False, reserve_logo_zone=True
        )
        title_box = slide.shapes.add_textbox(title_left, Inches(0.5), title_width, Inches(0.9))
        tf = title_box.text_frame
        p = tf.paragraphs[0]
        p.text = title or ""
        p.font.name = self.TITLE_FONT
        p.font.bold = True
        p.font.color.rgb = self.BRAND_COLORS["dark_blue"]
        self._fit_text_frame(
            title_box.text_frame,
            max_size=self._compute_title_font_size(title or "", False),
            bold=True,
            font_family=self.TITLE_FONT,
            min_size=16,
        )

        if images:
            img_path = images[0].get("path")
            if img_path and Path(img_path).exists():
                self._safe_add_picture(
                    slide,
                    Path(img_path),
                    title_left,
                    Inches(1.7),
                    width=title_width,
                    height=Inches(4.4),
                )

        self._add_footer(slide)
        self._add_watermark(slide)

    # ----------------------------------------------------------------------
    # Footer
    # ----------------------------------------------------------------------
    def _add_footer(self, slide):
        left = Inches(0.5)
        top = Inches(6.7)
        width = Inches(9.2)
        height = Inches(0.4)

        box = slide.shapes.add_textbox(left, top, width, height)
        tf = box.text_frame
        tf.clear()

        p1 = tf.paragraphs[0]
        p1.text = f"{len(self.prs.slides)}"
        p1.font.size = Pt(10)
        p1.font.color.rgb = self.BRAND_COLORS["dark_gray"]

    # ----------------------------------------------------------------------
    # Main PPT Build
    # ----------------------------------------------------------------------
    def create_presentation(self, title, subtitle, slides_content, include_agenda: bool = True):
        """Always rebuild from a clean template."""
        print(f"\n[PPT GENERATOR] ==========================================")
        print(f"  Creating presentation: '{title}'")
        print(f"  Subtitle: '{subtitle}'")
        print(f"  Number of slides to create: {len(slides_content)}")
        print(f"  Template: {self.template_path}")
        print(f"[PPT GENERATOR] ==========================================\n")
        
        self._reset_presentation()

        # Cover slide
        print(f"[PPT GENERATOR] Slide 1: COVER - '{title}'")
        self._add_cover_slide(title, subtitle)

        # Agenda if more than 3 slides (optional)
        titles = [s.get("title") for s in slides_content if s.get("title")]
        if include_agenda and len(titles) >= 3:
            print(f"[PPT GENERATOR] Slide 2: AGENDA - {len(titles)} items")
            self._add_single_column_slide("Agenda", [], titles)

        # Content slides
        for i, s in enumerate(slides_content):
            stype = s.get("type", "bullet_points")
            slide_title = s.get("title", "")
            content = s.get("content", [])
            bullets = s.get("bullets", [])
            if isinstance(content, str):
                content = [content]
            elif not isinstance(content, list):
                content = [str(content)] if content else []
            if isinstance(bullets, str):
                bullets = [bullets]
            elif not isinstance(bullets, list):
                bullets = [str(bullets)] if bullets else []
            template_style = s.get("template_style", "N/A")
            layout = (s.get("layout") or "").lower()
            table_payload = s.get("table") if isinstance(s.get("table"), dict) else None
            chart_payload = s.get("chart") if isinstance(s.get("chart"), dict) else None
            speaker_notes = s.get("speaker_notes")
            visual_plan = s.get("visual_plan")
            has_visual_plan = isinstance(visual_plan, dict) and bool(
                visual_plan.get("elements")
            )
            
            slide_num = len(self.prs.slides) + 1
            
            # Honor explicit payloads first, then layout hints with inference from content/bullets.
            if table_payload is not None or layout == "table":
                print(f"[PPT GENERATOR] Slide {slide_num}: TABLE - '{slide_title}' (template_style: {template_style})")
                self._add_table_slide(
                    slide_title,
                    table_payload or {},
                    content=content,
                    bullets=bullets,
                )
            elif chart_payload is not None or layout == "chart":
                print(f"[PPT GENERATOR] Slide {slide_num}: CHART - '{slide_title}' (template_style: {template_style})")
                self._add_chart_slide(
                    slide_title,
                    chart_payload or {},
                    content=content,
                    bullets=bullets,
                )
            elif s.get("images"):
                print(f"[PPT GENERATOR] Slide {slide_num}: IMAGE - '{slide_title}' (template_style: {template_style})")
                self._add_image_slide(slide_title, s["images"])
            elif stype == "section_header":
                print(f"[PPT GENERATOR] Slide {slide_num}: SECTION HEADER - '{slide_title}' (template_style: {template_style})")
                self._add_section_header(slide_title)
            elif s.get("layout") == "two_column":
                print(f"[PPT GENERATOR] Slide {slide_num}: TWO COLUMN - '{slide_title}' (bullets: {len(bullets)}, template_style: {template_style})")
                self._add_two_column_slide(slide_title, bullets, content, reserve_visual=has_visual_plan)
            else:
                print(f"[PPT GENERATOR] Slide {slide_num}: SINGLE COLUMN - '{slide_title}' (bullets: {len(bullets)}, content: {len(content)}, template_style: {template_style})")
                self._add_single_column_slide(slide_title, content, bullets, reserve_visual=has_visual_plan)

            try:
                current_slide = self.prs.slides[-1]
                payload_for_visual = dict(s)
                payload_for_visual["_reserve_visual"] = has_visual_plan
                self._apply_slide_enrichment(current_slide, payload_for_visual, speaker_notes, visual_plan)
            except Exception:
                # Enrichment should never block core deck generation.
                pass

        # Closing slide (brand-specific)
        print(f"[PPT GENERATOR] Slide {len(self.prs.slides) + 1}: CLOSING")
        self._add_closing_slide(title, subtitle)

        total_slides = len(self.prs.slides)
        print(f"\n[PPT GENERATOR] ==========================================")
        print(f"  COMPLETE: Generated {total_slides} slides")
        print(f"[PPT GENERATOR] ==========================================\n")
        
        bio = BytesIO()
        self.prs.save(bio)
        bio.seek(0)
        return bio
