# app/api/v1/agentic_generator.py
"""
Agentic Generator Endpoint
--------------------------

Consumes the slide_outline returned by /agentic_execute, generates native
PowerPoint slides using PPTGenerator with SW_HTML template variety selection.

Pipeline:

  1. Take slide_outline + plan (+ optional PPTRequest context).
  2. Call /agentic_finalize to have the LLM write each slide (FinalizeSlide list).
  3. Build HTML preview inline for frontend display.
  4. Use SW_HTML template catalog for variety, then generate native editable PPTX.

Templates: SW_HTML templates (1-16) are used for visual variety selection.
Output: Fully editable native PowerPoint slides.
"""

from __future__ import annotations

import base64
import os
import shutil
import subprocess
import tempfile
import re
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, HTTPException
from fastapi.responses import JSONResponse, Response
from pydantic import BaseModel

# NOTE: now importing from agentic_execute (async executor)
from app.api.v1.agentic_executer import ExecutionResponse, SlidePlanItem, SlideContent
from app.api.v1.agentic_finalize import (
    FinalizePayload,
    FinalizeResponse,
    FinalizeSlide,
    agentic_finalize as run_finalizer,
)
from app.schemas.ppt import PPTRequest
from app.services.ppt_generator import PPTGenerator
# SlideTemplateRenderer removed - depends on deleted Templates/Slides folder
from app.services.html_to_ppt_converter import HTMLToPPTConverter
from app.services.enhanced_html_to_ppt_converter import EnhancedHTMLToPPTConverter
from app.services.smart_html_to_ppt_converter import SmartHTMLToPPTConverter
from app.services.hybrid_html_to_ppt_converter import HybridHTMLToPPTConverter
from app.services.html_coding_agent import HTMLCodingAgent
from pathlib import Path

try:
    from app.services.slide_templates import render_manifest_html
except Exception:  # pragma: no cover
    render_manifest_html = None  # type: ignore

router = APIRouter()


# ---------------------------------------------------------------------------
# Optional planner schema (only needed for metadata)
# ---------------------------------------------------------------------------
try:  # pragma: no cover - planner models not required at runtime
    from app.api.v1.agentic_planner import SkyworkStylePlan  # type: ignore
except Exception:  # pragma: no cover
    class SkyworkStylePlan(BaseModel):
        run_id: str = ""
        created_at: str = ""
        objective: str = ""
        scope: Dict[str, Any] = {}


# ---------------------------------------------------------------------------
# Request / Response schemas
# ---------------------------------------------------------------------------
class GeneratorRequest(BaseModel):
    """
    Primary request for the agentic PPT generator.

    You can either:
      - pass slide_outline + plan directly, OR
      - pass the ExecutionResponse from /agentic_execute (which already has both).

    context (PPTRequest) is optional but recommended so the finalizer
    can see the original message/title/subtitle/domain/history.
    
    NEW: HTML Template Workflow
    ---------------------------
    use_html_templates: When True, uses SW_HTML templates for rendering
    html_slides: Optional pre-rendered HTML slides (bypasses HTML renderer)
    client_name: Client name for placeholder filling
    """

    slide_outline: Optional[List[SlidePlanItem]] = None
    plan: Optional[SkyworkStylePlan] = None
    execution: Optional[ExecutionResponse] = None
    context: Optional[PPTRequest] = None
    title: Optional[str] = None
    subtitle: Optional[str] = None
    download: bool = True  # when false, return JSON payload with html + base64 ppt
    
    # HTML template workflow parameters
    use_html_templates: bool = True  # Enable HTML-based rendering
    html_slides: Optional[List[Dict[str, Any]]] = None  # Pre-rendered HTML slides
    client_name: Optional[str] = None  # For placeholder filling
    use_deckspec_only: bool = False  # If true, skip finalizer and use outline content directly


class GeneratorPreview(BaseModel):
    success: bool
    title: str
    subtitle: str
    filename: str
    preview_html: str
    pptx_base64: str
    slide_count: int
    preview_slides: Optional[List[Dict[str, Any]]] = None


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def _sanitize_filename(title: str) -> str:
    safe = re.sub(r"[^a-zA-Z0-9_-]+", "_", title or "deck").strip("_") or "deck"
    return f"{safe[:80]}.pptx"


def _wrap_slide_with_css(slide_html: str) -> str:
    """Wrap individual slide HTML with inline CSS for standalone rendering."""
    # Inline CSS since Templates/Slides folder was removed
    css_content = """
        * { box-sizing: border-box; margin: 0; padding: 0; }
        body { font-family: 'Segoe UI', Arial, sans-serif; }
        .presentation { width: 1280px; margin: 0 auto; }
        .slide { width: 1280px; min-height: 720px; background: white; padding: 40px; position: relative; }
        .slide-title { font-size: 32px; font-weight: bold; color: #1b2a4a; margin-bottom: 20px; }
        .slide-content { font-size: 18px; color: #545454; line-height: 1.6; }
        .bullet-list { list-style: none; padding-left: 0; }
        .bullet-list li { margin-bottom: 12px; padding-left: 20px; position: relative; }
        .bullet-list li:before { content: '■'; color: #2A8FBD; position: absolute; left: 0; }
    """
    
    return f"""<!DOCTYPE html>
<html>
<head>
    <meta charset="UTF-8">
    <style>{css_content}</style>
</head>
<body style="margin:0; padding:0; background:#f4f4f4;">
    <div class="presentation">{slide_html}</div>
</body>
</html>"""


def _pptx_to_png_data_urls(pptx_bytes: bytes) -> List[Dict[str, Any]]:
    """
    Convert PPTX bytes to PNG data URLs using LibreOffice (soffice).
    Returns: [{index:int, url:str}]
    """
    soffice = shutil.which("soffice") or shutil.which("soffice.exe")
    if not soffice:
        return []

    with tempfile.TemporaryDirectory() as tmpdir:
        pptx_path = Path(tmpdir) / "deck.pptx"
        out_dir = Path(tmpdir) / "out"
        out_dir.mkdir(parents=True, exist_ok=True)
        pptx_path.write_bytes(pptx_bytes)

        cmd = [
            soffice,
            "--headless",
            "--convert-to",
            "png",
            "--outdir",
            str(out_dir),
            str(pptx_path),
        ]
        subprocess.run(cmd, check=False, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

        png_files = sorted(out_dir.glob("*.png"))
        results: List[Dict[str, Any]] = []
        for idx, png in enumerate(png_files):
            data = png.read_bytes()
            b64 = base64.b64encode(data).decode("utf-8")
            results.append({"index": idx, "url": f"data:image/png;base64,{b64}"})
        return results


def _resolve_title(
    payload: GeneratorRequest, plan: Optional[SkyworkStylePlan]
) -> Dict[str, str]:
    """
    Decide the deck title & subtitle using (in order of precedence):

      1. Explicit title/subtitle from GeneratorRequest
      2. PPTRequest context (payload.context)
      3. Plan objective/scope.topic
      4. Generic defaults
    """
    ctx = payload.context

    candidate_title = (
        payload.title
        or (ctx and ctx.title)
        or (plan and plan.objective)
        or "Generated Deck"
    )
    candidate_subtitle = (
        payload.subtitle
        or (ctx and ctx.subtitle)
        or (plan and plan.scope.get("topic", "") if plan else "")
        or "Company Brain"
    )

    user_prompt = (ctx and ctx.message and ctx.message.strip()) or ""

    def _sanitize(text: str, fallback: str) -> str:
        if not text:
            return fallback
        clean = " ".join(text.split())  # collapse whitespace/newlines
        if user_prompt and clean == user_prompt:
            return fallback
        if len(clean) > 120:
            return clean[:117].rstrip() + "..."
        return clean

    title = _sanitize(candidate_title, "Generated Deck")
    subtitle = _sanitize(candidate_subtitle, "Company Brain")

    return {"title": title, "subtitle": subtitle}


def _markdown_to_sections(md: str) -> Dict[str, List[str]]:
    """
    Split a markdown block into paragraphs + bullet strings.

    - Lines starting with '-' or '*' are treated as bullets.
    - Blank lines delimit paragraphs.
    """
    def _strip_markdown(text: str) -> str:
        if not text:
            return ""
        # links [text](url) -> text
        clean = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", text)
        # inline code `code` -> code
        clean = re.sub(r"`([^`]*)`", r"\1", clean)
        # bold/italic **text** or *text* or __text__ -> text
        clean = re.sub(r"(\*\*|__)(.*?)\1", r"\2", clean)
        clean = re.sub(r"(\*|_)([^*_]+)\1", r"\2", clean)
        # strip residual markdown markers (#, >, *, _)
        clean = re.sub(r"[#>`*_]+", "", clean)
        return clean.strip()

    paragraphs: List[str] = []
    bullets: List[str] = []
    buffer: List[str] = []

    for line in (md or "").splitlines():
        stripped = line.strip()
        if not stripped:
            if buffer:
                paragraphs.append(" ".join(buffer))
                buffer = []
            continue

        if stripped.startswith(("-", "*")):
            if buffer:
                paragraphs.append(" ".join(buffer))
                buffer = []
            bullets.append(stripped.lstrip("-* ").strip())
        else:
            buffer.append(stripped)

    if buffer:
        paragraphs.append(" ".join(buffer))

    # Clean markdown artifacts (e.g., **bold**) so PPT text is plain
    paragraphs = [txt for txt in (_strip_markdown(p) for p in paragraphs) if txt]
    bullets = [txt for txt in (_strip_markdown(b) for b in bullets) if txt]

    return {"paragraphs": paragraphs, "bullets": bullets}


def _outline_to_finalize(slide: SlidePlanItem) -> FinalizeSlide:
    """
    Convert a SlidePlanItem (outline/deckspec) into a FinalizeSlide without LLM rewrite.
    This preserves user-edited content as the single source of truth.
    """
    title = slide.title or "Untitled Slide"
    paragraphs = list((slide.content and slide.content.paragraphs) or [])
    bullets = list((slide.content and slide.content.bullets) or [])

    body_parts: List[str] = []
    if paragraphs:
        body_parts.extend(paragraphs)
    if bullets:
        body_parts.append("\n".join(f"- {b}" for b in bullets[:5]))

    narrative_md = "\n\n".join([f"# {title}"] + body_parts).strip()

    mapped_type = "section" if slide.type in ("section_title", "section", "title") else "bullets"

    return FinalizeSlide(
        index=slide.index,
        type=mapped_type,  # type: ignore[arg-type]
        title=title,
        narrative_md=narrative_md or f"# {title}",
        html_template="",
        render_payload=slide.data_hints or {},
    )


def _finalized_slide_to_generator_payload(slide: FinalizeSlide) -> Dict[str, Any]:
    """
    Convert a FinalizeSlide (LLM-authored) into the shape expected by PPTGenerator.

    PPTGenerator expects:

        {
            "type": "section_header" | "bullet_points",
            "title": "...",
            "content": ["paragraph 1", ...],
            "bullets": ["bullet 1", ...],
            "layout": "two_column" | "table" | "chart" | None,
            "table": {...} | None,
            "chart": {...} | None,
            "images": [{"path": "..."}] | []
        }
    """
    body = _markdown_to_sections(slide.narrative_md or "")

    table_payload = slide.render_payload.get("table")
    if table_payload is not None and not isinstance(table_payload, dict):
        table_payload = None

    chart_payload = slide.render_payload.get("chart")
    if chart_payload is not None and not isinstance(chart_payload, dict):
        chart_payload = None

    return {
        "type": "section_header"
        if slide.type in ("section", "section_title", "header")
        else "bullet_points",
        "title": slide.title or "Untitled Slide",
        "content": body["paragraphs"],
        "bullets": body["bullets"],
        "layout": slide.render_payload.get("layout"),
        "table": table_payload,
        "chart": chart_payload,
        "images": slide.render_payload.get("images") or [],
    }


def _finalized_slide_to_outline(slide: FinalizeSlide) -> SlidePlanItem:
    """
    Convert a FinalizeSlide back into a SlidePlanItem so we can render HTML
    via SlideTemplateRenderer when no HTML manifest is provided.
    """
    body = _markdown_to_sections(slide.narrative_md or "")

    slide_type = "section_title" if slide.type in ("section", "section_title") else "text"
    description = (
        body["paragraphs"][0]
        if slide_type == "section_title" and body["paragraphs"]
        else ""
    )

    content = SlideContent(
        paragraphs=body["paragraphs"],
        bullets=body["bullets"],
    )

    return SlidePlanItem(
        index=slide.index,
        type=slide_type,  # type: ignore[arg-type]
        title=slide.title or "Untitled Slide",
        subtitle=None,
        description=description,
        content=content,
        data_hints=slide.render_payload or {},
    )


# ---------------------------------------------------------------------------
# Endpoint
# ---------------------------------------------------------------------------
@router.post("/", response_model=None)
async def agentic_generator(payload: GeneratorRequest):
    """
    Render HTML slides from templates + generate PPTX from slide_outline.

    Flow:

      1. Validate we have a plan + slide_outline (either directly or via ExecutionResponse).
      2. Call agentic_finalize to let the LLM write each slide -> FinalizeResponse.
      3. Use HTML manifest if present; otherwise, fall back to SlideTemplateRenderer.
      4. Convert FinalizeSlide -> PPTGenerator payload and produce PPTX.
      5. Either:
         - return a binary PPTX download (download=True), or
         - return JSON preview with html + base64 PPTX (download=False).
    """
    # DEBUG: Log payload to verify HTML template workflow is requested
    import logging
    logging.info(f"???? AGENTIC GENERATOR CALLED")
    logging.info(f"???? use_html_templates: {payload.use_html_templates}")
    logging.info(f"???? client_name: {payload.client_name}")
    logging.info(f"???? html_slides provided: {payload.html_slides is not None}")
    
    # 1) Resolve plan
    plan = payload.plan or (payload.execution and payload.execution.plan)
    if plan is None:
        raise HTTPException(
            status_code=400,
            detail="plan is required (either top-level or inside execution)",
        )

    # 2) Resolve slide_outline
    slides = (
        payload.slide_outline
        or (payload.execution and payload.execution.slide_outline)
        or []
    )
    if not slides:
        raise HTTPException(
            status_code=400,
            detail="slide_outline is required (either top-level or inside execution)",
        )

    # 3) Deck title/subtitle
    metadata = _resolve_title(payload, plan)

    # 4) Build ExecutionResponse stub for the finalizer
    if payload.execution:
        execution_payload = payload.execution.model_copy(update={"slide_outline": slides})
    else:
        execution_payload = ExecutionResponse(
            success=True,
            plan=plan,
            slide_outline=slides,
            agent_trace=[],
            memory_updates={},
        )

    # 5) Build FinalizePayload and call the finalizer (LLM slide writer)
    finalized_slides: List[FinalizeSlide] = []
    manifest: Dict[str, Any] = {}

    if payload.use_deckspec_only:
        # Skip LLM rewrite; use outline content directly.
        finalized_slides = [_outline_to_finalize(s) for s in slides]
    else:
        finalize_payload = FinalizePayload(
            execution=execution_payload,
            title=metadata["title"],
            subtitle=metadata["subtitle"],
            domain=(payload.context and payload.context.domain),
            message=(payload.context and payload.context.message),
            history=(payload.context and payload.context.history),
        )

        finalized: FinalizeResponse = await run_finalizer(finalize_payload)

        # Drop any slide that just echoes the user's prompt (common when model returns the raw input)
        finalized_slides = finalized.slides
        if payload.context and payload.context.message:
            user_prompt = payload.context.message.strip()

            def _is_prompt_echo(s: FinalizeSlide) -> bool:
                title = (s.title or "").strip()
                narrative = (s.narrative_md or "").strip()
                return bool(user_prompt) and (
                    title == user_prompt
                    or narrative == user_prompt
                    or narrative.startswith(user_prompt[:80])
                )

            filtered = [s for s in finalized_slides if not _is_prompt_echo(s)]
            if filtered:
                finalized_slides = filtered

        manifest = finalized.html_manifest or {}

    # 6) HTML preview: use manifest-rendered HTML if available, else fallback renderer
    preview_html = manifest.get("rendered_html")
    if not preview_html and render_manifest_html is not None:
        try:
            preview_html = render_manifest_html(manifest)
        except Exception:
            preview_html = ""

    if not preview_html:
        # Generate simple preview HTML inline (Templates/Slides folder was deleted)
        slides_html = []
        for s in finalized_slides:
            sections = _markdown_to_sections(s.narrative_md or "")
            
            # Determine alignment/style based on type
            is_section = s.type in ("section", "section_title", "header")
            
            # Fixed 1280x720 base dimensions for consistent layout
            slide_style = (
                "position:relative;width:1280px;height:720px;overflow:hidden;"
                "box-shadow:0 4px 12px rgba(0,0,0,0.1);margin:20px auto;"
                "box-sizing:border-box;font-family:'Segoe UI',Arial,sans-serif;"
                "transform-origin: top center;" # Prepare for scaling
            )
            
            if is_section:
                # Centered dark blue section slide
                slide_style += (
                    "background:#1b2a4a;color:white;"
                    "display:flex;flex-direction:column;justify-content:center;align-items:center;text-align:center;"
                )
                h2_style = "color:white;font-size:54px;font-weight:bold;margin:0 0 24px 0;"
                div_style = "color:#e0e0e0;font-size:28px;max-width:900px;"
                bullet_marker = "•"
            else:
                # Standard content slide (white)
                slide_style += "background:white;color:#545454;padding:60px;"
                h2_style = (
                    "color:#1b2a4a;font-size:40px;font-weight:bold;margin:0 0 30px 0;"
                    "border-bottom: 3px solid #2A8FBD;padding-bottom:15px;width:100%;"
                )
                div_style = "font-size:24px;line-height:1.5;"
                bullet_marker = "■"
            
            bullets_html = "".join(
                f"<div style='margin-bottom:12px;display:flex;align-items:baseline;'>"
                f"<span style='color:#2A8FBD;margin-right:12px;'>{bullet_marker}</span>"
                f"<span>{b}</span></div>" 
                for b in (sections["bullets"] or [])
            )
            paragraphs_html = "".join(f"<p style='margin-bottom:20px;'>{p}</p>" for p in (sections["paragraphs"] or []))
            
            slide_html = f'''
            <div class="slide-wrapper">
                <div class="slide" style="{slide_style}">
                    <h2 style="{h2_style}">{s.title or "Untitled"}</h2>
                    <div style="{div_style}">
                        {paragraphs_html}
                        {bullets_html}
                    </div>
                    <!-- Footer placeholder -->
                    <div style="position:absolute;bottom:20px;left:60px;font-size:12px;opacity:0.6;">
                        Company | Your trusted advisor
                    </div>
                </div>
            </div>
            '''
            slides_html.append(slide_html)
        
        # Add scaling script for responsive preview
        script = """
        <script>
            function scaleSlides() {
                const slides = document.querySelectorAll('.slide');
                const wrappers = document.querySelectorAll('.slide-wrapper');
                const containerWidth = window.innerWidth - 40; // 20px padding per side
                const baseWidth = 1280;
                const scale = Math.min(1, containerWidth / baseWidth);
                
                slides.forEach((slide, idx) => {
                    slide.style.transform = `scale(${scale})`;
                    // Adjust wrapper height to match scaled height
                    const h = 720 * scale;
                    wrappers[idx].style.height = `${h + 40}px`; // +margin
                    wrappers[idx].style.width = '100%';
                    wrappers[idx].style.display = 'flex';
                    wrappers[idx].style.justifyContent = 'center';
                });
            }
            window.addEventListener('resize', scaleSlides);
            window.addEventListener('DOMContentLoaded', scaleSlides);
        </script>
        <style>
            body { margin: 0; padding: 20px; background: #f4f4f4; }
        </style>
        """
        
        preview_html = script + "".join(slides_html)

    # 7) Build PPTX: HTML template workflow OR traditional workflow
    import logging
    logging.info(f"🎯 STEP 7: Building PPTX - use_html_templates={payload.use_html_templates}")
    
    if payload.use_html_templates:
        # SW_HTML Template Workflow: HTML-first, single template for the deck
        logging.info("Entering SW_HTML template workflow (HTML-first)")
        try:
            html_slides_data = payload.html_slides
            # Use repo template (committed) for consistent results across environments
            assets_template = (
                Path(__file__).parent.parent.parent / "assets" / "templates" / "standard_output.pptx"
            )
            repo_template = (
                Path(__file__).parent.parent.parent.parent / "templates" / "Template.pptx"
            )
            fallback_template = (
                Path(__file__).parent.parent.parent.parent / "Template blank.pptx"
            )
            if assets_template.exists():
                template_path = assets_template
            elif repo_template.exists():
                template_path = repo_template
            else:
                template_path = fallback_template

            if not html_slides_data:
                logging.info("Generating HTML per slide using HTMLCodingAgent...")
                agent = HTMLCodingAgent()

                html_slides_data = []
                for idx, slide in enumerate(finalized_slides):
                    body = _markdown_to_sections(slide.narrative_md or "")
                    slide_data = {
                        "slide_number": idx + 1,
                        "title": slide.title or "",
                        "content": "\n".join(body["paragraphs"]),
                        "bullets": body["bullets"],
                        "type": slide.type or "content",
                        "is_cover": idx == 0,
                        "is_last": idx == len(finalized_slides) - 1,
                        "has_table": bool(slide.render_payload.get("table")),
                        "table": slide.render_payload.get("table"),
                        "chart": slide.render_payload.get("chart"),
                    }
                    html_result = agent.generate_slide_html(
                        slide_data,
                        template_num=None,
                    )
                    html_slides_data.append(
                        {
                            "html": html_result["html"],
                            "template_used": html_result["template_used"],
                            "template_name": html_result["template_name"],
                        }
                    )

                preview_html = "\n".join([s.get("html", "") for s in html_slides_data])
            else:
                logging.info(f"HTML slides provided ({len(html_slides_data)} slides), using provided HTML")
                preview_html = "\n".join([s.get("html", "") for s in html_slides_data])

            # Convert HTML to PPT using Hybrid converter (best visual fidelity)
            try:
                import asyncio
                from concurrent.futures import ThreadPoolExecutor

                def convert_html_to_ppt():
                    converter = HybridHTMLToPPTConverter()
                    template_arg = (
                        str(template_path) if template_path and template_path.exists() else None
                    )
                    return converter.create_presentation_from_html(
                        html_slides_data,
                        template_path=template_arg,
                    )

                loop = asyncio.get_event_loop()
                with ThreadPoolExecutor() as pool:
                    prs = await loop.run_in_executor(pool, convert_html_to_ppt)
            except Exception as e:
                with open("ppt_error_log.txt", "a") as f:
                    f.write(f"Hybrid HTML conversion failed: {str(e)}\n")
                logging.warning(f"Hybrid HTML conversion failed: {e}, falling back to smart converter")
                try:
                    html_converter = SmartHTMLToPPTConverter()
                    template_arg = (
                        str(template_path) if template_path and template_path.exists() else None
                    )
                    prs = html_converter.create_presentation_from_html(
                        html_slides_data,
                        template_path=template_arg,
                    )
                except Exception as e2:
                    logging.warning(f"Smart HTML conversion failed: {e2}, falling back to text-only")
                    html_converter = HTMLToPPTConverter()
                    prs = html_converter.create_presentation_from_html(html_slides_data)

            from io import BytesIO
            ppt_buffer = BytesIO()
            prs.save(ppt_buffer)
            ppt_buffer.seek(0)
            slide_count = len(html_slides_data)
            logging.info(f"Generated {slide_count} slides from HTML")

        except Exception as html_error:
            # Fallback to traditional method if anything fails
            import logging
            import traceback
            logging.error(f"??O HTML template conversion failed: {html_error}")
            with open("ppt_error_log.txt", "a") as f:
                f.write(f"HTML template conversion failed completely: {str(html_error)}\n{traceback.format_exc()}\n")
            logging.error(f"??O Full traceback: {traceback.format_exc()}")
            logging.warning("?s??,?  Falling back to traditional method")

            ppt_payload = [_finalized_slide_to_generator_payload(s) for s in finalized_slides]
            generator = PPTGenerator()
            ppt_buffer = generator.create_presentation(
                title=metadata["title"],
                subtitle=metadata["subtitle"],
                slides_content=ppt_payload,
            )
            slide_count = len(finalized_slides)
    else:
        # Traditional Workflow: Direct PPT generation
        ppt_payload = [_finalized_slide_to_generator_payload(s) for s in finalized_slides]
        generator = PPTGenerator()
        ppt_buffer = generator.create_presentation(
            title=metadata["title"],
            subtitle=metadata["subtitle"],
            slides_content=ppt_payload,
        )
        slide_count = len(finalized_slides)

    filename = _sanitize_filename(metadata["title"])

    # 8) Return binary PPTX (download=True) OR JSON preview (download=False)
    if payload.download:
        headers = {
            "Content-Disposition": f'attachment; filename="{filename}"',
            "X-Preview-HTML-Length": str(len(preview_html)),
            "X-Slide-Count": str(slide_count),
        }
        return Response(
            content=ppt_buffer.getvalue(),
            media_type=(
                "application/vnd.openxmlformats-officedocument."
                "presentationml.presentation"
            ),
            headers=headers,
        )

    ppt_bytes = ppt_buffer.getvalue()
    encoded_pptx = base64.b64encode(ppt_bytes).decode("utf-8")
    preview_slides = _pptx_to_png_data_urls(ppt_bytes)
    response_body = GeneratorPreview(
        success=True,
        title=metadata["title"],
        subtitle=metadata["subtitle"],
        filename=filename,
        preview_html=preview_html,
        pptx_base64=encoded_pptx,
        slide_count=slide_count,
        preview_slides=preview_slides or None,
    )
    return JSONResponse(content=response_body.model_dump())
