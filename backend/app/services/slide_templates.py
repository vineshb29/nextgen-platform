from __future__ import annotations
from typing import Any, Dict, List
import html
import json

# Simple HTML templates per slide type. These are content-only; the real title slide
# is added by the PPT renderer separately. Use data-* attributes where the renderer
# expects chart/table metadata.

TEMPLATES: Dict[str, str] = {
    "section-default": """
    <section class=\"slide slide--section\">
      <h2>{title}</h2>
      <div class=\"narrative\">{narrative_html}</div>
    </section>
    """.strip(),
    "bullets-default": """
    <section class=\"slide slide--bullets\">
      <h2>{title}</h2>
      <ul>
        {items_html}
      </ul>
    </section>
    """.strip(),
    "two-column-default": """
    <section class=\"slide slide--two-col\">
      <h2>{title}</h2>
      <div class=\"cols\">
        <div class=\"column column--left\">
          <h3>{left_title}</h3>
          <ul>{left_items_html}</ul>
        </div>
        <div class=\"column column--right\">
          <h3>{right_title}</h3>
          <ul>{right_items_html}</ul>
        </div>
      </div>
    </section>
    """.strip(),
    "chart-default": """
    <section class=\"slide slide--chart\" data-chart-type=\"{chart_type}\" data-categories='{categories_json}' data-series='{series_json}'>
      <h2>{title}</h2>
      <div class=\"chart-meta\">
        <span>Type: {chart_type}</span>
      </div>
    </section>
    """.strip(),
    "table-default": """
    <section class=\"slide slide--table\">
      <h2>{title}</h2>
      <table>
        <thead>
          <tr>{header_cells}</tr>
        </thead>
        <tbody>
          {rows_html}
        </tbody>
      </table>
    </section>
    """.strip(),
    "image-default": """
    <section class=\"slide slide--image\">
      <h2>{title}</h2>
      <p class=\"image-description\">{image_description}</p>
    </section>
    """.strip(),
}


def pick_template_id(slide_type: str) -> str:
    mapping = {
        "section": "section-default",
        "bullets": "bullets-default",
        "two-column": "two-column-default",
        "chart": "chart-default",
        "table": "table-default",
        "image": "image-default",
    }
    return mapping.get(slide_type, "bullets-default")


def _escape(s: str) -> str:
    return html.escape(s or "", quote=False)


def _attach_slide_attrs(html_fragment: str, slide: Dict[str, Any]) -> str:
    template = slide.get("template")
    theme = slide.get("theme")
    attrs = []
    if template:
        attrs.append(f'data-template="{_escape(template)}"')
    if theme:
        attrs.append(f'data-theme="{_escape(theme)}"')
    if attrs and "<section" in html_fragment:
        attr_str = " ".join(attrs)
        return html_fragment.replace("<section", f"<section {attr_str}", 1)
    return html_fragment


def _md_to_bullets(md: str) -> List[str]:
    items: List[str] = []
    for line in (md or "").splitlines():
        t = line.strip()
        if t.startswith("- ") or t.startswith("* "):
            items.append(t[2:].strip())
    return items


def _md_to_html_paragraphs(md: str) -> str:
    parts: List[str] = []
    buf: List[str] = []
    for line in (md or "").splitlines():
        if not line.strip():
            if buf:
                parts.append(f"<p>{_escape(' '.join(buf))}</p>")
                buf = []
        else:
            buf.append(line.strip())
    if buf:
        parts.append(f"<p>{_escape(' '.join(buf))}</p>")
    return "\n".join(parts)


def render_slide_html(slide: Dict[str, Any]) -> str:
    """
    Render a single slide to HTML using predefined templates.
    Expects shape like FinalizeSlide: { index, type, title, narrative_md, render_payload }
    """
    stype = slide.get("type") or "bullets"
    title = _escape(slide.get("title") or "Untitled")
    md = slide.get("narrative_md") or ""
    payload = slide.get("render_payload") or {}
    tid = pick_template_id(stype)

    if tid == "section-default":
        html_fragment = TEMPLATES[tid].format(title=title, narrative_html=_md_to_html_paragraphs(md))
        return _attach_slide_attrs(html_fragment, slide)

    if tid == "bullets-default":
        items = _md_to_bullets(md)
        if not items:
            # fallback to paragraphs if no bullet syntax present
            narrative_html = _md_to_html_paragraphs(md)
            html_fragment = TEMPLATES["section-default"].format(title=title, narrative_html=narrative_html)
            return _attach_slide_attrs(html_fragment, slide)
        items_html = "\n".join(f"<li>{_escape(it)}</li>" for it in items[:10])
        html_fragment = TEMPLATES[tid].format(title=title, items_html=items_html)
        return _attach_slide_attrs(html_fragment, slide)

    if tid == "two-column-default":
        left_title = _escape(payload.get("left_title") or "Left")
        right_title = _escape(payload.get("right_title") or "Right")
        left_points = payload.get("left_points") or []
        right_points = payload.get("right_points") or []
        left_items_html = "\n".join(f"<li>{_escape(x)}</li>" for x in left_points[:8])
        right_items_html = "\n".join(f"<li>{_escape(x)}</li>" for x in right_points[:8])
        html_fragment = TEMPLATES[tid].format(
            title=title,
            left_title=left_title,
            right_title=right_title,
            left_items_html=left_items_html,
            right_items_html=right_items_html,
        )
        return _attach_slide_attrs(html_fragment, slide)

    if tid == "chart-default":
        chart_type = (payload.get("chart_type") or "column").lower()
        categories = payload.get("categories") or []
        series = payload.get("series") or []
        html_fragment = TEMPLATES[tid].format(
            title=title,
            chart_type=_escape(chart_type),
            categories_json=_escape(json.dumps(categories)),
            series_json=_escape(json.dumps(series)),
        )
        return _attach_slide_attrs(html_fragment, slide)

    if tid == "table-default":
        headers = payload.get("headers") or []
        rows = payload.get("rows") or []
        header_cells = "".join(f"<th>{_escape(h)}</th>" for h in headers[:8])
        rows_html = "\n".join(
            "<tr>" + "".join(f"<td>{_escape(str(cell))}</td>" for cell in (row or [])[:8]) + "</tr>"
            for row in rows[:20]
        )
        html_fragment = TEMPLATES[tid].format(title=title, header_cells=header_cells, rows_html=rows_html)
        return _attach_slide_attrs(html_fragment, slide)

    if tid == "image-default":
        image_desc = _escape(payload.get("image_description") or md or "Diagram / illustration")
        html_fragment = TEMPLATES[tid].format(title=title, image_description=image_desc)
        return _attach_slide_attrs(html_fragment, slide)

    # Fallback to section template
    html_fragment = TEMPLATES["section-default"].format(title=title, narrative_html=_md_to_html_paragraphs(md))
    return _attach_slide_attrs(html_fragment, slide)


def render_manifest_html(manifest: Dict[str, Any]) -> str:
    """Render the entire presentation HTML (content slides only)."""
    slides = (manifest or {}).get("presentation", {}).get("slides", [])
    parts: List[str] = []
    for s in slides:
        try:
            parts.append(render_slide_html(s))
        except Exception:
            continue
    return "\n".join(parts)
