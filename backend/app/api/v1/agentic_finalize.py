# app/api/v1/agentic_finalize.py
"""PowerPoint generation finalization: from ExecutionResponse → LLM slides + HTML manifest."""

from __future__ import annotations

import asyncio
import json
import logging
import re
import uuid
from typing import Any, Dict, List, Optional, Literal

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from app.api.v1.agentic_planner import SkyworkStylePlan
from app.api.v1.agentic_executer import (
    ExecutionResponse,
    AgentTraceEvent,
    _trace,
    SlidePlanItem,
)

logger = logging.getLogger(__name__)
router = APIRouter()

# --- Optional orchestrator helpers (if available) ---
try:
    from app.services.chat_orchestrator import (
        pf_history_from_messages,
        run_chat_pipeline,
        resolve_domain,
    )

    HAVE_ORCHESTRATOR = True
except Exception:
    HAVE_ORCHESTRATOR = False

# --- Optional template system (if available) ---
try:
    from app.services.slide_templates import render_manifest_html, pick_template_id

    HAVE_TEMPLATES = True
except Exception:
    HAVE_TEMPLATES = False


# ----------------------------------------------------------------------------- #
# Models
# ----------------------------------------------------------------------------- #

class FinalizeSlide(BaseModel):
    """
    Final slide representation used for:
      - HTML manifest
      - PPTGenerator payload (via agentic_generator helpers)
    """
    index: int
    type: Literal["section", "bullets", "two-column", "chart", "table", "image"]
    title: str

    narrative_md: str = Field(
        ...,
        description="LLM-authored markdown text for the slide (headlines, bullets, annotations).",
    )
    html_template: str = Field(
        "",
        description="Template id/snippet - filled by template picker when available.",
    )
    render_payload: Dict[str, Any] = Field(default_factory=dict)


class FinalizePayload(BaseModel):
    """
    Input to /agentic_finalize.

    execution: ExecutionResponse from /agentic_execute
    title/subtitle/domain/message/history: optional metadata/context.
    """
    execution: ExecutionResponse
    title: Optional[str] = None
    subtitle: Optional[str] = None
    domain: Optional[str] = None
    message: Optional[str] = None
    history: Optional[List[Dict[str, str]]] = None


class FinalizeResponse(BaseModel):
    success: bool
    run_id: str
    plan: SkyworkStylePlan
    slides: List[FinalizeSlide]
    agent_trace: List[AgentTraceEvent]
    html_manifest: Dict[str, Any] = Field(default_factory=dict)
    memory_updates: Dict[str, Any] = Field(default_factory=dict)


# ----------------------------------------------------------------------------- #
# Suggestions Models
# ----------------------------------------------------------------------------- #

class SuggestionItem(BaseModel):
    slide_index: int
    field: Literal["title", "subtitle", "paragraphs", "bullets"]
    action: Literal["replace", "append"]
    value: Any
    rationale: Optional[str] = None


class SuggestionsResponse(BaseModel):
    success: bool
    suggestions: List[SuggestionItem]
    agent_trace: List[AgentTraceEvent]


# ----------------------------------------------------------------------------- #
# Helpers
# ----------------------------------------------------------------------------- #

def _map_slide_type(raw_type: str, data_hints: Dict[str, Any] | None = None
                    ) -> Literal["section", "bullets", "two-column", "chart", "table", "image"]:
    """
    Normalize slide type coming from the executor into one of the FinalizeSlide literals.

    - Executor only uses: "section_title" | "text" today.
    - We also allow hints via data_hints["layout"] (two_column/chart/table/image).
    """
    t = (raw_type or "").lower()
    layout = ((data_hints or {}).get("layout") or "").lower()

    # Layout hint wins if present
    if layout in {"two-column", "two_column"}:
        return "two-column"
    if layout in {"chart", "graph"}:
        return "chart"
    if layout == "table":
        return "table"
    if layout in {"image", "picture"}:
        return "image"

    # Fall back to structural type
    if t in {"section", "section_title", "title"}:
        return "section"

    # Default text slide → bullets
    return "bullets"


async def _llm_make_slide(
    slide: SlidePlanItem,
    plan: SkyworkStylePlan,
    user_title: Optional[str],
    user_subtitle: Optional[str],
    domain: str,
    message_text: str,
    history: Optional[List[Dict[str, str]]],
) -> Optional[FinalizeSlide]:
    """
    Ask the orchestrator (LLM) to generate markdown + render payload for one slide.

    Notes:
      • async and awaits run_chat_pipeline (fixes coroutine bug)
      • uses the SlidePlanItem content (paragraphs + bullets) so it
        respects the outline + clarifying questions
      • returns FinalizeSlide typed with canonical slide types
    """
    if not HAVE_ORCHESTRATOR:
        return None

    # Slide plan content as JSON to keep structure
    content_dict = {
        "paragraphs": list(slide.content.paragraphs or []),
        "bullets": list(slide.content.bullets or []),
    }

    mapped_type = _map_slide_type(slide.type, slide.data_hints)

    qa_pairs = []
    if plan.clarifying_questions and plan.clarifying_answers:
        for q, a in zip(plan.clarifying_questions, plan.clarifying_answers):
            qa_pairs.append(f"Q: {q}\nA: {a}")
    qa_text = "\n\n".join(qa_pairs)

    # ---- Build LLM prompt
    prompt = f"""
You are a senior presentation writer.

You are given a planned slide with:
- index
- structural type (section vs content)
- title, optional description
- structured content (paragraphs + bullets) from the planning phase
- data_hints (layout/table/chart/image hints)

Your job:
- Rewrite/expand this into crisp, presentation-ready MARKDOWN.
- Preserve the intent and structure of the planned content.
- Use at most 5 bullets per slide.
- Do NOT make every content slide bullet-only.
- Prefer paragraph-led content for explanatory slides (1-2 short paragraphs).
- Use bullets for list/checklist-style content, and mixed paragraph+bullets only when useful.
- If it's a section slide, focus on a strong heading and 1–2 short lines.
- Do NOT include the user's raw prompts (e.g. "can you make...") in the slide text.

Return ONE JSON object. Do NOT return any text outside the JSON.

JSON FORMAT (no extra keys):

{{
  "narrative_md": "Markdown string for the slide, using headings and bullets.",
  "render_payload": {{
    "chart": null | {{
      "type": "bar" | "line" | "pie" | "doughnut",
      "categories": ["Category A", "Category B"],
      "series": [
        {{ "name": "Series 1", "values": [10, 20] }},
        {{ "name": "Series 2", "values": [8, 16] }}
      ],
      "show_data_labels": true,
      "show_legend": false,
      "number_format": "0.##",
      "palette": "deep",
      "x_axis_title": "Optional X axis title",
      "y_axis_title": "Optional Y axis title"
    }},
    "table": null | {{
      "columns": ["Column 1", "Column 2"],
      "rows": [["A", "1"], ["B", "2"]]
    }},
    "images": null | [
      {{ "path": "...", "caption": "..." }}
    ],
    "layout": null | "two_column" | "chart" | "table" | "image"
  }}
}}

DATA RULES:
- If the slide has numeric comparisons, trends, KPIs, or time-series: set layout="chart" and provide a chart payload.
- If the slide has matrix-style/tabular information: set layout="table" and provide a table payload.
- Keep chart/table data compact and presentation-ready (max ~12 categories, max 4 series).

SLIDE PLAN:
- index: {slide.index}
- structural_type: {slide.type}
- mapped_finalize_type: {mapped_type}
- title: {slide.title}
- description: {slide.description}
- content: {json.dumps(content_dict, ensure_ascii=False)}
- data_hints: {json.dumps(slide.data_hints or {}, ensure_ascii=False)}

DECK CONTEXT:
- deck_title: {user_title or plan.objective}
- deck_subtitle: {user_subtitle or ""}
- objective: {plan.objective}
- domain: {domain}
- user_message: {message_text}
CLARIFYING QUESTIONS & ANSWERS:
{qa_text}
    """.strip()

    # ---- Build conversation history
    msgs = list(history or [])
    
    # DEBUG logic
    if slide.index == 0:  # Only log once per run usually
        if plan.clarifying_answers:
             logger.info(f"???? [FINALIZER] Using clarifying answers in prompt: {plan.clarifying_answers}")
        else:
             logger.info("???? [FINALIZER] No clarifying answers found in plan")
    msgs.append({"role": "user", "content": prompt})
    history_pf = pf_history_from_messages(msgs)

    try:
        raw = await run_chat_pipeline(
            domain=resolve_domain(domain),
            history_pf=history_pf,
            user_text=prompt,
            combined_prompt=prompt,
            attachments_text="",
            persona="slide-writer",
        )

        # run_chat_pipeline could return different shapes; normalize to text
        if isinstance(raw, tuple):
            text = raw[0] or ""
        elif isinstance(raw, dict):
            text = raw.get("text") or raw.get("answer") or ""
        else:
            text = raw or ""

        # Extract JSON from ```json ... ``` if present
        match = re.search(r"```json\s*(.*?)\s*```", text, re.DOTALL | re.IGNORECASE)
        json_str = match.group(1).strip() if match else text.strip()

        try:
            obj = json.loads(json_str)
        except Exception:
            # Last-chance: replace single quotes with double quotes
            obj = json.loads(json_str.replace("'", '"'))

        narrative = obj.get("narrative_md", "").strip()
        payload = obj.get("render_payload", {}) or {}

        # Ensure we carry forward layout hint if the model forgot it
        if "layout" not in payload and (slide.data_hints or {}).get("layout"):
            payload["layout"] = slide.data_hints["layout"]

        return FinalizeSlide(
            index=slide.index,
            type=mapped_type,
            title=slide.title or "Untitled Slide",
            narrative_md=narrative or f"# {slide.title or 'Untitled Slide'}",
            html_template="",
            render_payload=payload,
        )

    except Exception as exc:
        logger.error(f"_llm_make_slide failed for slide {slide.index}: {exc}")
        return None


def _deterministic_slide(slide: SlidePlanItem, plan: SkyworkStylePlan) -> FinalizeSlide:
    """Fallback deterministic slide if the LLM/orchestrator is unavailable or fails."""
    theme = plan.scope.get("brand") or "Company Corporate"
    title = slide.title or "Untitled"
    desc = (slide.description or "").strip()
    head = f"# {title}\n"
    lead = f"{desc}\n\n" if desc else ""

    # Use the planned bullets/paragraphs when present
    bullets = list(slide.content.bullets or [])
    paragraphs = list(slide.content.paragraphs or [])
    bullet_md = "\n".join(f"- {b}" for b in bullets[:5]) if bullets else ""

    # Section slides vs others
    mapped_type = _map_slide_type(slide.type, slide.data_hints)
    if mapped_type == "section":
        narrative = f"{head}{lead}*{theme} theme*"
    else:
        paragraph_block = "\n\n".join(paragraphs).strip() if paragraphs else ""
        if paragraph_block and bullet_md:
            body = f"{paragraph_block}\n\n{bullet_md}"
        elif paragraph_block:
            body = paragraph_block
        elif bullet_md:
            body = bullet_md
        else:
            body = "Summary content will be added."
        narrative = f"{head}{lead}{body}"

    return FinalizeSlide(
        index=slide.index,
        type=mapped_type,
        title=title,
        narrative_md=narrative,
        html_template="",
        render_payload=slide.data_hints or {},
    )


def _html_manifest_from_slides(plan: SkyworkStylePlan, slides: List[FinalizeSlide]) -> Dict[str, Any]:
    """Build the HTML manifest / DSL for UI preview."""
    theme = plan.scope.get("brand") or "Company Corporate"
    return {
        "meta": {
            "run_id": plan.run_id,
            "created_at": plan.created_at,
            "objective": plan.objective,
            "theme": {"name": theme},
        },
        "presentation": {
            "container": "<div class='presentation'></div>",
            "slides": [
                {
                    "index": s.index,
                    "type": s.type,
                    "title": s.title,
                    "template": s.html_template,
                    "narrative_md": s.narrative_md,
                    "render_payload": s.render_payload,
                }
                for s in slides
            ],
        },
    }


def _extract_json_block(text: str) -> str:
    if not text:
        return ""
    match = re.search(r"```json\s*(.*?)\s*```", text, re.DOTALL | re.IGNORECASE)
    if match:
        return match.group(1).strip()
    match = re.search(r"```\s*(.*?)\s*```", text, re.DOTALL | re.IGNORECASE)
    if match:
        return match.group(1).strip()
    # fallback: try to find first json object
    start = text.find("{")
    end = text.rfind("}")
    if start != -1 and end != -1 and end > start:
        return text[start : end + 1].strip()
    return text.strip()


# ----------------------------------------------------------------------------- #
# Endpoint
# ----------------------------------------------------------------------------- #

@router.post("", response_model=FinalizeResponse)
async def agentic_finalize(payload: FinalizePayload) -> FinalizeResponse:
    """
    Finalize a confirmed outline (ExecutionResponse) into LLM-authored slide content
    and HTML DSL scaffold. Does NOT render PPTX - only prepares HTML manifest.
    """
    if not payload or not payload.execution:
        raise HTTPException(status_code=400, detail="Execution payload is required.")

    exe = payload.execution
    if not exe.success or not exe.slide_outline:
        raise HTTPException(status_code=400, detail="Execution must include slide_outline.")

    plan = exe.plan
    trace = list(exe.agent_trace or [])
    trace.append(_trace("finalize:init", "Finalization started", {"slides_in": len(exe.slide_outline)}))

    domain = payload.domain or "Tax"
    user_title = payload.title
    user_subtitle = payload.subtitle
    user_message = payload.message or ""
    history = payload.history or []

    sem = asyncio.Semaphore(3)

    async def _bounded_make_slide(slide: SlidePlanItem) -> Optional[FinalizeSlide]:
        async with sem:
            return await _llm_make_slide(
                slide=slide,
                plan=plan,
                user_title=user_title,
                user_subtitle=user_subtitle,
                domain=domain,
                message_text=user_message,
                history=history,
            )

    tasks = [_bounded_make_slide(slide) for slide in exe.slide_outline]
    results = await asyncio.gather(*tasks)

    finalized: List[FinalizeSlide] = []
    for slide, llm_slide in zip(exe.slide_outline, results):
        finalized.append(llm_slide or _deterministic_slide(slide, plan))

    # Attach HTML templates if available
    if HAVE_TEMPLATES:
        for fs in finalized:
            try:
                fs.html_template = pick_template_id(fs.type)  # type: ignore[arg-type]
            except Exception:
                pass

    manifest = _html_manifest_from_slides(plan, finalized)
    trace.append(_trace("finalize:manifest", "HTML scaffold prepared", {"slides": len(finalized)}))

    if HAVE_TEMPLATES:
        try:
            rendered_html = render_manifest_html(manifest)
            manifest["rendered_html"] = rendered_html
        except Exception as exc:
            logger.warning(f"Failed to render manifest HTML: {exc}")

    # Carry forward + extend memory updates
    memory = dict(exe.memory_updates or {})
    memory.setdefault("last_outline_slide_count", len(finalized))
    memory.setdefault("default_theme", plan.scope.get("brand") or "Company Corporate")

    return FinalizeResponse(
        success=True,
        run_id=str(uuid.uuid4()),
        plan=plan,
        slides=finalized,
        agent_trace=trace + [_trace("finalize:done", "Finalization complete")],
        html_manifest=manifest,
        memory_updates=memory,
    )


# ----------------------------------------------------------------------------- #
# Suggestions Endpoint
# ----------------------------------------------------------------------------- #

@router.post("/suggestions", response_model=SuggestionsResponse)
async def agentic_finalize_suggestions(payload: FinalizePayload) -> SuggestionsResponse:
    """
    Generate LLM suggestions for the user-edited deck overview.
    Suggestions are returned for review (not auto-applied).
    """
    if not payload or not payload.execution:
        raise HTTPException(status_code=400, detail="Execution payload is required.")

    exe = payload.execution
    if not exe.success or not exe.slide_outline:
        raise HTTPException(status_code=400, detail="Execution must include slide_outline.")

    if not HAVE_ORCHESTRATOR:
        return SuggestionsResponse(success=True, suggestions=[], agent_trace=[])

    plan = exe.plan
    trace: List[AgentTraceEvent] = []
    trace.append(_trace("suggest:init", "Suggestion generation started", {"slides_in": len(exe.slide_outline)}))

    domain = payload.domain or "Tax"
    history = payload.history or []

    sem = asyncio.Semaphore(3)

    async def _make_slide_suggestions(slide: SlidePlanItem) -> List[SuggestionItem]:
        content_dict = {
            "paragraphs": list(slide.content.paragraphs or []),
            "bullets": list(slide.content.bullets or []),
        }

        prompt = f"""
You are a slide editor. Propose improvements as SUGGESTIONS only.
Do NOT rewrite the slide directly. Return JSON only.

RULES:
- Provide at most 2 suggestions for this slide.
- Suggestions can target: title, subtitle, paragraphs, bullets.
- Each suggestion must include action ("replace" or "append") and value.
- Keep suggestions consistent with the user-provided content. No new facts.

JSON FORMAT:
{{
  "suggestions": [
    {{
      "field": "title|subtitle|paragraphs|bullets",
      "action": "replace|append",
      "value": "string or array",
      "rationale": "short reason"
    }}
  ]
}}

SLIDE:
index: {slide.index}
title: {slide.title}
subtitle: {slide.subtitle or ""}
description: {slide.description or ""}
content: {json.dumps(content_dict, ensure_ascii=False)}

DECK CONTEXT:
objective: {plan.objective}
domain: {domain}
        """.strip()

        msgs = list(history)
        msgs.append({"role": "user", "content": prompt})
        history_pf = pf_history_from_messages(msgs)

        try:
            async with sem:
                raw = await run_chat_pipeline(
                    domain=resolve_domain(domain),
                    history_pf=history_pf,
                    user_text=prompt,
                    combined_prompt=prompt,
                    attachments_text="",
                    persona="slide-suggestions",
                )

            if isinstance(raw, tuple):
                text = raw[0] or ""
            elif isinstance(raw, dict):
                text = raw.get("text") or raw.get("answer") or ""
            else:
                text = raw or ""

            json_str = _extract_json_block(text)
            obj = json.loads(json_str) if json_str else {}
            items = obj.get("suggestions") if isinstance(obj, dict) else []

            suggestions: List[SuggestionItem] = []
            for item in items or []:
                if not isinstance(item, dict):
                    continue
                suggestions.append(
                    SuggestionItem(
                        slide_index=slide.index,
                        field=item.get("field", "paragraphs"),
                        action=item.get("action", "replace"),
                        value=item.get("value"),
                        rationale=item.get("rationale"),
                    )
                )
            return suggestions
        except Exception as exc:
            logger.warning(f"Suggestion generation failed for slide {slide.index}: {exc}")
            return []

    tasks = [_make_slide_suggestions(slide) for slide in exe.slide_outline]
    results = await asyncio.gather(*tasks)
    flattened = [s for group in results for s in group]

    trace.append(_trace("suggest:done", "Suggestions ready", {"suggestions": len(flattened)}))
    return SuggestionsResponse(success=True, suggestions=flattened, agent_trace=trace)
