# app/api/v1/agentic_execute.py
"""
Agentic Execution Endpoint
- Input: Edited Skywork-style plan (from /agentic/plan) + optional PPTRequest context
- Behavior: Executes the plan's tasks up to a list of slide plans:
    • T0: Generate search queries
    • T1: Run research (SearchIndex/WebSearch) and consolidate to KB JSON
    • T2: Generate slide plans

- Output: Slide plan outline (per-slide text + metadata),
          updated plan (may carry path_hints for artifacts),
          agent trace, and memory updates (research/kb/slide_plans).

Slide types are simplified:
  - section_title: title + subtitle
  - text: title + content (paragraphs and/or bullet points)
"""
from __future__ import annotations

import json
import re
import inspect
from typing import Any, Dict, List, Optional, Literal, Tuple
from datetime import datetime

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field, validator

from app.schemas.ppt import PPTRequest

# ----------------- Imports from planner (unchanged models) -----------------
try:
    from app.api.v1.agentic_planner import (
        SkyworkStylePlan,
        AgentTraceEvent,
        PlanTask,
        PlanMilestone,
        PlanTool,
        PlanArtifact,
        PlanRisk,
        EvaluationRubric,
        PlanMemoryHints,
        _now_iso,  # utility
        _trace,    # utility
    )
    HAVE_PLANNER_TYPES = True
except Exception:
    HAVE_PLANNER_TYPES = False

    class AgentTraceEvent(BaseModel):
        ts: str
        phase: str
        message: str
        payload: Optional[Dict[str, Any]] = None

    class SkyworkStylePlan(BaseModel):
        run_id: str
        created_at: str
        project_id: Optional[str] = None
        objective: str
        scope: Dict[str, Any]
        assumptions: List[str]
        constraints: List[str]
        phases: List[str]
        milestones: List[Dict[str, Any]]
        tasks: List[Dict[str, Any]]
        artifacts: List[Dict[str, Any]]
        tools_catalog: List[Dict[str, Any]]
        risks: List[Dict[str, Any]]
        evaluation: Dict[str, Any]
        clarifying_questions: List[str]
        clarifying_answers: Optional[List[str]] = None
        memory_hints: Dict[str, Any]
        next_actions: List[str]

    def _now_iso() -> str:
        return datetime.utcnow().isoformat() + "Z"

    def _trace(
        phase: str,
        message: str,
        payload: Optional[Dict[str, Any]] = None,
    ) -> AgentTraceEvent:
        return AgentTraceEvent(ts=_now_iso(), phase=phase, message=message, payload=payload or {})


# ----------------- Orchestrator (optional) -----------------
try:
    from app.services.chat_orchestrator import (
        run_chat_pipeline,
        pf_history_from_messages,
        resolve_domain,
    )

    HAVE_ORCHESTRATOR = True
except Exception:
    HAVE_ORCHESTRATOR = False

    def run_chat_pipeline(*args, **kwargs) -> str:
        raise RuntimeError("chat_orchestrator not available")

    def pf_history_from_messages(messages):  # passthrough
        return messages

    def resolve_domain(domain: str) -> str:
        return domain or "Tax"


# ----------------- Search router + search agent (optional) -----------------
try:
    from app.router.helpers import call_router  # @retry decorated in your codebase
except Exception:
    call_router = None  # graceful fallback

try:
    from app.services.search_agent import search_agent as _search_agent
except Exception:
    _search_agent = None  # graceful fallback

router = APIRouter()

# ----------------- Models -----------------
SlideType = Literal["section_title", "text"]


class SlideContent(BaseModel):
    paragraphs: List[str] = Field(default_factory=list)
    bullets: List[str] = Field(default_factory=list)

    @validator("paragraphs", "bullets", pre=True)
    def _coerce_list(cls, v):
        if v is None:
            return []
        if isinstance(v, str):
            return [v]
        if isinstance(v, (list, tuple)):
            return [str(x) for x in v]
        return [str(v)]


class SlidePlanItem(BaseModel):
    index: int
    type: SlideType
    title: str
    subtitle: Optional[str] = None
    description: Optional[str] = None
    content: SlideContent = Field(default_factory=SlideContent)
    data_hints: Dict[str, Any] = Field(default_factory=dict)

    @validator("index")
    def _nonnegative(cls, v):
        if v < 0:
            raise ValueError("index must be >= 0")
        return v


class ExecutionRequest(BaseModel):
    plan: SkyworkStylePlan
    context: Optional[PPTRequest] = None
    draft_outline: Optional[List[SlidePlanItem]] = None


class ExecutionResponse(BaseModel):
    success: bool
    plan: SkyworkStylePlan
    slide_outline: List[SlidePlanItem]
    agent_trace: List[AgentTraceEvent]
    memory_updates: Dict[str, Any] = Field(default_factory=dict)


# ----------------- Helpers -----------------
def _safe_len(obj: Any) -> int:
    try:
        return len(obj)  # type: ignore
    except Exception:
        return 0


def _prefer(v, default):
    return v if v is not None else default


def _plan_normalize(plan: SkyworkStylePlan) -> SkyworkStylePlan:
    phases = plan.phases or []
    canonical = ["research", "plan_slides"]
    for ph in canonical:
        if ph not in phases:
            phases.append(ph)

    scope = dict(plan.scope or {})
    slide_types = scope.get("slide_types") or ["section_title", "text"]
    scope["slide_types"] = slide_types
    plan.scope = scope
    plan.phases = phases
    return plan


def _derive_theme_tokens(plan: SkyworkStylePlan) -> Dict[str, Any]:
    prefs = getattr(plan, "memory_hints", None) and getattr(plan.memory_hints, "preferences", {}) or {}
    theme = prefs.get("default_theme") or plan.scope.get("brand") or "Company Corporate"
    presets = {
        "Company Corporate": {
            "colors": {
                "purple": (102, 45, 145),
                "orange": (255, 102, 0),
                "dark_blue": (0, 51, 102),
                "light_gray": (242, 242, 242),
                "dark_gray": (89, 89, 89),
            },
            "fonts": {"title": "Calibri", "body": "Calibri"},
        },
        "Minimalist": {"colors": {}, "fonts": {"title": "Inter", "body": "Inter"}},
        "Modern Gradient": {"colors": {}, "fonts": {"title": "Satoshi", "body": "Satoshi"}},
    }
    return {"theme_name": theme, **presets.get(theme, presets["Company Corporate"])}


# ----------------- NEW: Research, KB, Slide Plan executors -----------------
def _build_research_queries(plan: SkyworkStylePlan, ctx: Optional[PPTRequest], max_q: int = 5) -> List[str]:
    queries: List[str] = []
    if ctx and ctx.message:
        queries.append(ctx.message.strip())
    if plan.objective:
        queries.append(plan.objective.strip())

    for t in plan.tasks[:3]:
        nm = getattr(t, "name", None) or (isinstance(t, dict) and t.get("name")) or ""
        if nm:
            domain_hint = ctx.domain if ctx and ctx.domain else ""
            queries.append(f"{nm} overview {domain_hint}".strip())

    for m in plan.milestones[:2]:
        nm = getattr(m, "name", None) or (isinstance(m, dict) and m.get("name")) or ""
        if nm:
            queries.append(f"{nm} key facts")

    seen = set()
    out: List[str] = []
    for q in queries:
        qn = q.strip()
        if qn and qn.lower() not in seen:
            seen.add(qn.lower())
            out.append(qn)
        if len(out) >= max_q:
            break
    return out


def _inline_uri(run_id: str, name: str) -> str:
    return f"inline://{run_id}/{name}"


def _ensure_artifact_path(
    plan: SkyworkStylePlan,
    name: str,
    path_hint: str,
    description: Optional[str] = None,
):
    try:
        for a in plan.artifacts:
            if getattr(a, "name", None) == name or (isinstance(a, dict) and a.get("name") == name):
                if hasattr(a, "path_hint"):
                    a.path_hint = path_hint  # type: ignore
                elif isinstance(a, dict):
                    a["path_hint"] = path_hint  # type: ignore
                return
        plan.artifacts.append(
            PlanArtifact(name=name, kind="json", description=description or "", path_hint=path_hint)
        )
    except Exception:
        pass


def _route_engine(question: str, domain: str, trace: List[AgentTraceEvent]) -> Dict[str, Any]:
    if call_router is None:
        trace.append(_trace("research", "Router unavailable; using default engine", {"question": question}))
        return {"engine": "default", "domain": domain}
    try:
        routed = call_router(question=question, client=None, deployment=None, system_prompt=None)
        trace.append(_trace("research", "Router selected engine", {"question": question, "routed": routed}))
        return routed or {"engine": "default", "domain": domain}
    except Exception as e:
        trace.append(
            _trace("research", "Router failed; using default engine", {"question": question, "error": str(e)})
        )
        return {"engine": "default", "domain": domain}


def _search_once(query: str, domain: str, top_k: int, trace: List[AgentTraceEvent]) -> Dict[str, Any]:
    if _search_agent is None:
        trace.append(
            _trace("research", "search_agent unavailable; returning empty result", {"query": query})
        )
        return {"query": query, "engine": "default", "results": [], "kb_text": "", "citations": []}
    try:
        res = _search_agent(user_query=query, domain=domain or "Tax", top_k=top_k)
        engine = res.get("engine") or res.get("source") or "search"
        citations = res.get("citations") or []
        items = res.get("raw_hits") or res.get("results") or []
        if not items and citations:
            items = [
                {
                    "title": cit.get("title") or cit.get("source") or "",
                    "url": cit.get("url") or cit.get("source") or "",
                    "snippet": cit.get("snippet") or "",
                    "summary": cit.get("snippet") or "",
                    "source": cit.get("source") or "",
                    "score": cit.get("score"),
                }
                for cit in citations
                if isinstance(cit, dict)
            ]
        if not items and res.get("kb_text"):
            items = [
                {
                    "title": query,
                    "url": "",
                    "snippet": str(res.get("kb_text") or "")[:500],
                    "summary": str(res.get("kb_text") or "")[:500],
                    "source": "search_agent",
                    "score": None,
                }
            ]
        trace.append(
            _trace("research", "Search executed", {"query": query, "engine": engine, "count": len(items)})
        )
        return {
            "query": query,
            "engine": engine,
            "results": items,
            "raw_hits": res.get("raw_hits") or res.get("results") or [],
            "kb_text": res.get("kb_text") or "",
            "citations": citations,
        }
    except Exception as e:
        trace.append(_trace("research", "Search error", {"query": query, "error": str(e)}))
        return {"query": query, "engine": "search", "results": [], "kb_text": "", "citations": []}


def _execute_research(plan: SkyworkStylePlan, ctx: Optional[PPTRequest], trace: List[AgentTraceEvent]) -> Dict[str, Any]:
    needs_research = False
    for t in plan.tasks:
        name = (getattr(t, "name", "") or (isinstance(t, dict) and t.get("name"))) or ""
        tools = getattr(t, "tools", None) or (isinstance(t, dict) and t.get("tools")) or []
        if "research" in name.lower() or any(
            isinstance(x, dict) and str(x.get("name", "")).lower() == "searchindex" for x in tools
        ):
            needs_research = True
            break

    if not needs_research:
        trace.append(_trace("research", "No research task detected; skipping"))
        return {"queries": [], "by_query": [], "citations": {}}

    domain = (ctx and ctx.domain) or "Tax"
    queries = _build_research_queries(plan, ctx, max_q=5)
    by_query: List[Dict[str, Any]] = []
    citations: Dict[str, Dict[str, Any]] = {}

    for q in queries:
        _route_engine(q, domain, trace)
        res = _search_once(q, domain, top_k=5, trace=trace)
        items = res.get("results", [])
        for it in items:
            cid = f"C{len(citations) + 1}"
            citations[cid] = {
                "title": it.get("title") or "",
                "url": it.get("url") or it.get("link") or "",
                "snippet": it.get("snippet") or it.get("summary") or "",
                "engine": res.get("engine"),
                "score": it.get("score"),
                "published_at": it.get("published_at") or it.get("date"),
            }
            it["citation_id"] = cid
        by_query.append({"query": q, "engine": res.get("engine"), "results": items})

    research = {"domain": domain, "queries": queries, "by_query": by_query, "citations": citations}
    _ensure_artifact_path(
        plan,
        "research.json",
        _inline_uri(plan.run_id, "research.json"),
        "Compiled search results + citations",
    )
    trace.append(
        _trace("research", "Research artifact ready", {"queries": len(queries), "citations": len(citations)})
    )
    return research


def _execute_kb_consolidation(plan: SkyworkStylePlan, research: Dict[str, Any], trace: List[AgentTraceEvent]) -> Dict[str, Any]:
    facts: List[Dict[str, Any]] = []
    entities: Dict[str, int] = {}
    domain = research.get("domain") or "Tax"

    for bq in research.get("by_query", []):
        for it in bq.get("results", []):
            snippet = (it.get("snippet") or it.get("summary") or "").strip()
            title = (it.get("title") or "").strip()
            if not (title or snippet):
                continue
            fact_text = title if len(title) >= 20 else (title + " — " + snippet)[:240]
            facts.append(
                {
                    "text": fact_text,
                    "citation_id": it.get("citation_id"),
                    "source_url": it.get("url") or it.get("link"),
                    "tags": [domain],
                }
            )
            for tok in re.findall(r"\b[A-Z][a-zA-Z0-9\-]{2,}\b", title):
                entities[tok] = entities.get(tok, 0) + 1

    kb = {
        "domain": domain,
        "topics": list(
            {
                (bq.get("query") or "").strip().lower()
                for bq in research.get("by_query", [])
                if (bq.get("query") or "").strip()
            }
        ),
        "entities": [
            {"name": n, "count": c}
            for n, c in sorted(entities.items(), key=lambda x: -x[1])
        ][:25],
        "facts": facts[:200],
    }
    _ensure_artifact_path(
        plan,
        "kb_updates.json",
        _inline_uri(plan.run_id, "kb_updates.json"),
        "Local KB facts/taxonomy with citations",
    )
    trace.append(
        _trace("kb", "KB artifact ready", {"facts": len(kb["facts"]), "entities": len(kb["entities"])})
    )
    return kb


# ---------------------------------------------------------------------------
#                   🔧  Deterministic Slide Plan Generator
# ---------------------------------------------------------------------------
def _deterministic_slide_plans(
    plan: SkyworkStylePlan,
    ctx: Optional[PPTRequest],
    kb: Dict[str, Any],
) -> List[SlidePlanItem]:
    """
    Simple heuristic-based slide planner used when LLM plans are unavailable.
    Produces a stable, safe fallback deck.
    """
    slides: List[SlidePlanItem] = []
    idx = 0

    def add_slide(
        s_type: SlideType,
        title: str,
        subtitle: Optional[str] = None,
        description: Optional[str] = None,
        paragraphs: Optional[List[str]] = None,
        bullets: Optional[List[str]] = None,
        data_hints: Optional[Dict[str, Any]] = None,
    ):
        nonlocal idx
        slides.append(
            SlidePlanItem(
                index=idx,
                type=s_type,
                title=title,
                subtitle=subtitle,
                description=description or "",
                content=SlideContent(
                    paragraphs=paragraphs or [],
                    bullets=(bullets or [])[:5],
                ),
                data_hints=data_hints or {},
            )
        )
        idx += 1

    # ---- Title slide -----------------------------------------------------
    # Prefer short topic if available, else objective, but truncate if too long
    raw_title = (plan.scope.get("topic") or plan.objective or "Presentation").strip()
    if len(raw_title) > 80:
         # Fallback to shorter default if title is sentence-length
         raw_title = plan.scope.get("topic") or "Presentation"

    objective = raw_title
    subtitle_parts = []

    # Do NOT include ctx.message (the prompt) as it creates messy title slides
    if ctx and getattr(ctx, "domain", None):
        subtitle_parts.append(f"Domain: {ctx.domain}")
    if plan.project_id:
        subtitle_parts.append(f"Project: {plan.project_id}")
    
    # Add date or default branding if empty
    if not subtitle_parts:
        subtitle_parts.append("Company Brain")

    subtitle = " • ".join(subtitle_parts)

    add_slide(
        s_type="section_title",
        title=objective,
        subtitle=subtitle,
        description="Auto-generated title slide.",
    )

    # ---- Scope slide -----------------------------------------------------
    scope_text = ""
    try:
        if plan.scope:
            scope_text = json.dumps(plan.scope, indent=2)[:800]
    except Exception:
        pass

    assumptions = getattr(plan, "assumptions", []) or []
    constraints = getattr(plan, "constraints", []) or []

    if scope_text or assumptions or constraints:
        bullets = []
        if assumptions:
            bullets.append("Assumptions: " + ", ".join(assumptions[:5]))
        if constraints:
            bullets.append("Constraints: " + ", ".join(constraints[:5]))

        paragraphs = []
        if scope_text:
            paragraphs.append("Scope Summary:\n" + scope_text)

        add_slide(
            "text",
            "Scope, Assumptions & Constraints",
            paragraphs=paragraphs,
            bullets=bullets,
            description="Extracted from plan metadata.",
        )

    # ---- KB topics -------------------------------------------------------
    topics = kb.get("topics", []) if isinstance(kb, dict) else []
    if topics:
        topic_preview = ", ".join(str(t) for t in topics[:4])
        add_slide(
            "text",
            "Key Topics Identified",
            paragraphs=[f"The research clusters around: {topic_preview}."] if topic_preview else [],
            bullets=topics[:3],
            description="Derived from research queries.",
        )

    # ---- KB entities -----------------------------------------------------
    ents = kb.get("entities", []) if isinstance(kb, dict) else []
    if ents:
        entity_summaries = []
        for e in ents[:5]:
            if isinstance(e, dict) and e.get("name"):
                entity_summaries.append(f"{e['name']} ({e.get('count', '?')} mentions)")
        paragraph = (
            "Most frequently referenced entities: " + ", ".join(entity_summaries) + "."
            if entity_summaries
            else ""
        )
        add_slide(
            "text",
            "Key Entities",
            paragraphs=[paragraph] if paragraph else [],
            description="Entities frequently appearing in research results.",
        )

    # ---- Facts chunking --------------------------------------------------
    facts = kb.get("facts", []) if isinstance(kb, dict) else []
    if facts:
        chunk_size = 5
        for i in range(0, min(len(facts), 20), chunk_size):
            chunk = facts[i : i + chunk_size]
            fact_lines = [f.get("text", "")[:160] for f in chunk if f.get("text")]
            paragraphs: List[str] = []
            bullets: List[str] = []
            if fact_lines:
                # Alternate style so fallback decks are not all bullet slides.
                if (i // chunk_size) % 2 == 0:
                    paragraphs = fact_lines[:2]
                    bullets = fact_lines[2:5]
                else:
                    bullets = fact_lines[:5]
            add_slide(
                "text",
                f"Research Highlights {i//chunk_size + 1}",
                paragraphs=paragraphs,
                bullets=bullets,
                description="Most relevant extracted facts.",
            )

    # ---- Ensure at least 5 slides ---------------------------------------
    while len(slides) < 5:
        add_slide("text", f"Additional Insights {len(slides)}", bullets=["Content TBD"])

    return slides


# ---------------------------------------------------------------------------
#                     LLM Slide Planner (optional)
# ---------------------------------------------------------------------------
async def _attempt_llm_slide_plans(
    plan: SkyworkStylePlan,
    ctx: Optional[PPTRequest],
    kb: Dict[str, Any],
) -> Optional[List[SlidePlanItem]]:
    if not HAVE_ORCHESTRATOR:
        return None

    domain = (ctx and ctx.domain) or plan.scope.get("domain") or "Tax"
    kb_topics = kb.get("topics", [])[:5]
    kb_entities = [
        e.get("name") for e in kb.get("entities", [])[:5] if isinstance(e, dict)
    ]

    qa_pairs = []
    if plan.clarifying_questions and plan.clarifying_answers:
        for q, a in zip(plan.clarifying_questions, plan.clarifying_answers):
            qa_pairs.append(f"Q: {q}\nA: {a}")
    qa_text = "\n\n".join(qa_pairs)

    prompt = f"""
You are a senior presentation planner. Convert this plan and KB into a list of slide plans.
Return ONLY a single ```json``` fenced block.

JSON FORMAT:
{{
  "slides": [
    {{
      "index": 0,
      "type": "section_title" | "text",
      "title": "Slide title",
      "subtitle": "Optional subtitle for section_title slides",
      "description": "Optional short description",
      "content": {{
         "paragraphs": ["Paragraph 1", "Paragraph 2"],
         "bullets": ["Bullet 1", "Bullet 2"]
      }},
      "data_hints": {{
         "layout": null | "two_column" | "table" | "chart" | "image",
         "table": null | {{
            "columns": ["Column 1", "Column 2"],
            "rows": [["A", "1"], ["B", "2"]]
         }},
         "chart": null | {{
            "type": "bar" | "line" | "pie" | "doughnut",
            "categories": ["Category A", "Category B"],
            "series": [{{"name":"Series 1","values":[10,20]}}]
         }}
      }}
    }}
  ]
}}

RULES:
- Use ONLY \"section_title\" and \"text\" slide types.
- section_title slides: title + subtitle. Content optional.
- text slides: include paragraphs and/or bullets (max 5).
- Do NOT make all text slides bullet-only; keep a mix of paragraph-led, bullet-led, and mixed slides.
- For explanatory slides, prefer 1-2 concise paragraphs and optional supporting bullets.
- If the slide has numeric comparisons/trends, set data_hints.layout="chart" and include chart payload.
- If the slide has clear matrix/tabular data, set data_hints.layout="table" and include table payload.
- Decks typically have 8–12 slides unless user said otherwise.
- Index must be 0-based and strictly increasing.
- Use KB topics/entities when possible.
- Do NOT use the user's raw prompt (e.g. "can you make a presentation...") as the slide title or subtitle. Use a professional title.

OBJECTIVE: {plan.objective}
SCOPE: {json.dumps(plan.scope)}
ASSUMPTIONS: {json.dumps(plan.assumptions)}
CONSTRAINTS: {json.dumps(plan.constraints)}
CLARIFYING QUESTIONS & ANSWERS:
{qa_text}

KB_TOPICS: {json.dumps(kb_topics)}
KB_ENTITIES: {json.dumps(kb_entities)}
DOMAIN: {domain}
USER_MESSAGE: {(ctx and ctx.message) or ''}
"""
    messages: List[Dict[str, Any]] = []
    if ctx and ctx.history:
        messages.extend(ctx.history)
    messages.append({"role": "user", "content": prompt})
    history_pf = pf_history_from_messages(messages)

    # DEBUG: Log clarifying answers usage
    import logging
    logger = logging.getLogger(__name__)
    if plan.clarifying_answers:
        logger.info(f"???? [EXECUTOR] Using clarifying answers in prompt: {plan.clarifying_answers}")
    else:
        logger.info("???? [EXECUTOR] No clarifying answers found in plan")

    try:
        maybe = run_chat_pipeline(
            domain=resolve_domain(domain),
            history_pf=history_pf,
            user_text=prompt,
            combined_prompt=prompt,
            attachments_text="",
            persona="planner-slide-plans",
        )

        text_result = await maybe if inspect.iscoroutine(maybe) else maybe
        if isinstance(text_result, tuple):
            text_result = text_result[0] or ""
        elif isinstance(text_result, dict):
            text_result = text_result.get("text") or text_result.get("answer") or ""
        else:
            text_result = text_result or ""

        match = re.search(r"```json\s*(.*?)\s*```", text_result, re.DOTALL | re.IGNORECASE)
        raw = match.group(1) if match else text_result
        data = json.loads(raw)

        slides = data.get("slides") if isinstance(data, dict) else data
        if not isinstance(slides, list) or not slides:
            return None

        normalized: List[SlidePlanItem] = []
        for i, slide_data in enumerate(slides):
            if not isinstance(slide_data, dict):
                continue
            stype = slide_data.get("type") or ("section_title" if i == 0 else "text")
            stype = "section_title" if str(stype).lower().startswith("section") else "text"

            content_raw = slide_data.get("content") or {}
            if isinstance(content_raw, dict):
                paragraphs = content_raw.get("paragraphs")
                bullets = content_raw.get("bullets")
            else:
                paragraphs = content_raw
                bullets = []

            content = SlideContent(paragraphs=paragraphs, bullets=bullets)

            normalized.append(
                SlidePlanItem(
                    index=int(slide_data.get("index", i)),
                    type=stype,  # type: ignore[arg-type]
                    title=slide_data.get("title") or f"Slide {i+1}",
                    subtitle=slide_data.get("subtitle"),
                    description=slide_data.get("description") or "",
                    content=content,
                    data_hints=slide_data.get("data_hints") or {},
                )
            )

        return normalized or None
    except Exception:
        return None


# ---------------------------------------------------------------------------
#                     Slide Plan Executor
# ---------------------------------------------------------------------------
async def _execute_slide_plans(
    plan: SkyworkStylePlan,
    ctx: Optional[PPTRequest],
    kb: Dict[str, Any],
    draft: Optional[List[SlidePlanItem]],
    trace: List[AgentTraceEvent],
) -> List[SlidePlanItem]:

    slide_plans: Optional[List[SlidePlanItem]] = None

    if HAVE_ORCHESTRATOR:
        slide_plans = await _attempt_llm_slide_plans(plan, ctx, kb)

    if not slide_plans:
        trace.append(_trace("planner", "LLM unavailable; using deterministic slide plans"))
        slide_plans = _deterministic_slide_plans(plan, ctx, kb)

    if draft:
        trace.append(
            _trace(
                "merge",
                "Merging user draft slide plans with synthesized slide plans",
                {"draft_count": len(draft), "synth_count": len(slide_plans)},
            )
        )
        merged: Dict[int, SlidePlanItem] = {s.index: s for s in slide_plans}
        for d in draft:
            merged[d.index] = d
        slide_plans = list(merged.values())

    slide_plans = sorted(slide_plans, key=lambda s: s.index)
    for i, s in enumerate(slide_plans):
        s.index = i

    if not any(s.type == "section_title" for s in slide_plans) and slide_plans:
        slide_plans[0].type = "section_title"

    _ensure_artifact_path(
        plan,
        "slide_plans.json",
        _inline_uri(plan.run_id, "slide_plans.json"),
        "Ordered slide plans",
    )
    trace.append(_trace("planner", "Slide plans artifact ready", {"slides": len(slide_plans)}))
    return slide_plans


# ---------------------------------------------------------------------------
#                     Main Execution Pipeline
# ---------------------------------------------------------------------------
async def _execute_tasks_to_outline(
    plan: SkyworkStylePlan,
    ctx: Optional[PPTRequest],
    draft: Optional[List[SlidePlanItem]],
    trace: List[AgentTraceEvent],
) -> Tuple[List[SlidePlanItem], Dict[str, Any], Dict[str, Any]]:
    trace.append(_trace("execute", "Normalizing plan"))
    plan = _plan_normalize(plan)

    research = _execute_research(plan, ctx, trace)

    kb = (
        _execute_kb_consolidation(plan, research, trace)
        if research.get("queries")
        else {"domain": (ctx and ctx.domain) or "Tax", "topics": [], "entities": [], "facts": []}
    )

    slide_plans = await _execute_slide_plans(plan, ctx, kb, draft, trace)

    return slide_plans, research, kb


# ---------------------------------------------------------------------------
#                     API Endpoint Handler
# ---------------------------------------------------------------------------
@router.post("", response_model=ExecutionResponse)
async def agentic_execute(payload: ExecutionRequest) -> ExecutionResponse:
    if not payload or not payload.plan:
        raise HTTPException(status_code=400, detail="Plan is required")

    trace: List[AgentTraceEvent] = []
    trace.append(_trace("init", "Agentic execution started", {"run_id": payload.plan.run_id}))

    plan = payload.plan
    try:
        plan = _plan_normalize(plan)
    except Exception as e:
        trace.append(_trace("normalize", "Plan normalization failed", {"error": str(e)}))

    outline, research, kb = await _execute_tasks_to_outline(
        plan, payload.context, payload.draft_outline, trace
    )

    memory_updates: Dict[str, Any] = {}
    try:
        theme_tokens = _derive_theme_tokens(plan)
        memory_updates = {
            "default_theme": theme_tokens.get("theme_name"),
            "last_used_domain": (payload.context and payload.context.domain) or "Tax",
            "last_outline_slide_count": len(outline),
            "research": {
                "queries": research.get("queries", []),
                "citations_count": len(research.get("citations", {})),
                "inline_uri": _inline_uri(plan.run_id, "research.json"),
            },
            "kb": {
                "facts": len(kb.get("facts", [])),
                "entities": len(kb.get("entities", [])),
                "inline_uri": _inline_uri(plan.run_id, "kb_updates.json"),
            },
            "slide_plans": {
                "slides": len(outline),
                "inline_uri": _inline_uri(plan.run_id, "slide_plans.json"),
            },
        }
    except Exception:
        pass

    trace.append(_trace("done", "Slide plans ready", {"slides": len(outline)}))

    return ExecutionResponse(
        success=True,
        plan=plan,
        slide_outline=outline,
        agent_trace=trace,
        memory_updates=memory_updates,
    )
