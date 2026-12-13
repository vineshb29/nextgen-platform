# app/api/v1/agentic_planner.py
"""
Agentic Planning Endpoint (PPTRequest-based)
- Input: PPTRequest (same object you already use for /generate and /download)
- Output: Skywork-style hierarchical plan + agent_trace for frontend visibility.

This drop-in preserves all existing classes/schemas/endpoint signatures while:
- Adding explicit Research (SearchIndex), Local KB consolidation (KBStore), and Slide Summaries steps.
- Strengthening the LLM prompt to require those steps.
- Making JSON extraction robust and coercing partial LLM outputs into a valid plan object.
"""
from __future__ import annotations

import json
import re
import uuid
from datetime import datetime
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from app.schemas.ppt import PPTRequest
from app.core.llm_client import chat

# --------------------------------------------------------------------
# Existing models (unchanged schemas)
# --------------------------------------------------------------------
class PlanTool(BaseModel):
    name: str
    purpose: str
    inputs: Dict[str, Any] = Field(default_factory=dict)
    outputs: Dict[str, Any] = Field(default_factory=dict)


class PlanArtifact(BaseModel):
    name: str
    kind: str
    description: Optional[str] = None
    path_hint: Optional[str] = None


class PlanRisk(BaseModel):
    name: str
    description: str
    mitigation: str
    trigger_signals: Optional[List[str]] = None


class PlanMilestone(BaseModel):
    id: str
    name: str
    success_criteria: List[str]
    eta_hint: Optional[str] = None
    artifacts_expected: List[str] = Field(default_factory=list)


class PlanTask(BaseModel):
    id: str
    name: str
    owner: str
    description: str
    inputs: Dict[str, Any] = Field(default_factory=dict)
    outputs: Dict[str, Any] = Field(default_factory=dict)
    tools: List[PlanTool] = Field(default_factory=list)
    produces_artifacts: List[str] = Field(default_factory=list)
    depends_on: List[str] = Field(default_factory=list)
    acceptance_tests: List[str] = Field(default_factory=list)


class EvaluationRubric(BaseModel):
    dimensions: List[str]
    checks: List[str]


class PlanMemoryHints(BaseModel):
    preferences: Dict[str, Any] = Field(default_factory=dict)
    project_context: Dict[str, Any] = Field(default_factory=dict)
    recall_keys: List[str] = Field(default_factory=list)


class SkyworkStylePlan(BaseModel):
    run_id: str
    created_at: str
    project_id: Optional[str] = None

    objective: str
    scope: Dict[str, Any]
    assumptions: List[str]
    constraints: List[str]

    phases: List[str]
    milestones: List[PlanMilestone]
    tasks: List[PlanTask]

    artifacts: List[PlanArtifact]
    tools_catalog: List[PlanTool]
    risks: List[PlanRisk]
    evaluation: EvaluationRubric
    clarifying_questions: List[str]
    clarifying_answers: Optional[List[str]] = None
    memory_hints: PlanMemoryHints

    next_actions: List[str]


class AgentTraceEvent(BaseModel):
    ts: str
    phase: str
    message: str
    payload: Optional[Dict[str, Any]] = None


class PlanningResponse(BaseModel):
    success: bool
    plan: SkyworkStylePlan
    agent_trace: List[AgentTraceEvent]


# Try to reuse your orchestrator (optional; endpoint still works without it)
try:
    from app.services.chat_orchestrator import (
        run_chat_pipeline,
        pf_history_from_messages,
        resolve_domain,
        compact_attachments_text,
    )
    HAVE_ORCHESTRATOR = True
except Exception:
    HAVE_ORCHESTRATOR = False

    def run_chat_pipeline(*args, **kwargs) -> str:
        raise RuntimeError("chat_orchestrator not available")

    def pf_history_from_messages(messages):
        return messages

    def resolve_domain(domain: str) -> str:
        return domain or "Tax"

    def compact_attachments_text(_attachments) -> str:
        return ""


router = APIRouter()

DEFAULT_DOMAIN = "Tax"
DOMAIN_KEYWORDS = {
    "ESG": [
        "esg",
        "sustainab",
        "csrd",
        "taxonomy",
        "net zero",
        "climate",
        "carbon",
    ],
    "Trade": [
        "trade",
        "customs",
        "import",
        "export",
        "supply chain",
        "sanction",
        "tariff",
    ],
    "Legal": [
        "legal",
        "case law",
        "court",
        "regulation",
        "compliance",
        "statute",
    ],
    "Audit": [
        "audit",
        "assurance",
        "workpaper",
        "internal control",
        "testing",
    ],
    "Tax": [
        "tax",
        "vat",
        "transfer pricing",
        "withholding",
        "fiscal",
    ],
}


def _infer_domain(payload: PPTRequest) -> str:
    if payload.domain and payload.domain.strip():
        return payload.domain.strip()

    haystack_parts = [payload.message or "", payload.title or "", payload.subtitle or ""]
    haystack = " ".join(haystack_parts).lower()

    for domain, keywords in DOMAIN_KEYWORDS.items():
        if any(keyword in haystack for keyword in keywords):
            return domain

    return DEFAULT_DOMAIN


# -----------------
# Helpers
# -----------------
def _now_iso() -> str:
    return datetime.utcnow().isoformat() + "Z"


def _trace(phase: str, message: str, payload: Optional[Dict[str, Any]] = None) -> AgentTraceEvent:
    return AgentTraceEvent(ts=_now_iso(), phase=phase, message=message, payload=payload or {})


# -----------------
# JSON extraction helpers (DEDUPED)
# -----------------
_JSON_FENCE = re.compile(r"```json\s*(.*?)\s*```", re.DOTALL | re.IGNORECASE)
_ANY_FENCE = re.compile(r"```\s*([\s\S]*?)\s*```", re.DOTALL)

_REQUIRED_TOP_KEYS = {
    "objective",
    "scope",
    "assumptions",
    "constraints",
    "phases",
    "milestones",
    "tasks",
    "artifacts",
    "tools_catalog",
    "risks",
    "evaluation",
    "clarifying_questions",
    "memory_hints",
    "next_actions",
}


def _snip(obj: Any, n: int = 400) -> str:
    try:
        if isinstance(obj, str):
            s = obj
        else:
            try:
                s = json.dumps(obj, ensure_ascii=False)
            except Exception:
                s = repr(obj)
        return s.replace("\ufeff", "").replace("\u200b", "")[:n].replace("\n", "\\n")
    except Exception:
        return "<unprintable>"


def _normalize_quotes(s: str) -> str:
    return (
        s.replace("“", '"')
        .replace("”", '"')
        .replace("‘", "'")
        .replace("’", "'")
        .replace("`", '"')
    )


def _strip_control_chars(s: str) -> str:
    return (
        s.replace("\ufeff", "")
        .replace("\u200b", "")
        .replace("\u200c", "")
        .replace("\u200d", "")
    )


def _remove_trailing_commas(s: str) -> str:
    # Remove trailing commas before } or ]
    return re.sub(r",(\s*[}\]])", r"\1", s)


def _sanitize_json_text(s: str) -> str:
    s = _strip_control_chars(s)
    s = _normalize_quotes(s)
    s = _remove_trailing_commas(s)
    s = s.replace("…", "...")
    return s.strip()


def _extract_json_fence(text: str) -> str:
    if not text:
        return ""
    m = _JSON_FENCE.search(text)
    if m:
        return m.group(1).strip()
    m = _ANY_FENCE.search(text)
    if m:
        return m.group(1).strip()
    return ""


def _find_all_balanced_json(text: str) -> List[str]:
    """
    Return a list of ALL balanced JSON object/array substrings in text.
    Ignores braces inside strings. Returns list of candidates (strings).
    """
    if not text:
        return []

    candidates: List[str] = []
    n = len(text)
    starts = [i for i, ch in enumerate(text) if ch in "{["]

    for start in starts:
        ch0 = text[start]
        end_ch = "}" if ch0 == "{" else "]"
        depth = 0
        in_str = False
        esc = False
        for j in range(start, n):
            c = text[j]
            if in_str:
                if esc:
                    esc = False
                elif c == "\\":
                    esc = True
                elif c == '"':
                    in_str = False
                continue
            else:
                if c == '"':
                    in_str = True
                    continue
                if c == ch0:
                    depth += 1
                elif c == end_ch:
                    depth -= 1
                    if depth == 0:
                        candidates.append(text[start : j + 1])
                        break

    uniq: List[str] = []
    seen = set()
    for c in sorted(candidates, key=len, reverse=True):
        c_strip = c.strip()
        if c_strip not in seen:
            uniq.append(c_strip)
            seen.add(c_strip)
    return uniq


def _score_candidate_text_for_root_keys(s: str) -> int:
    """
    Score heuristic: prefer strings that look like the ROOT object.
    Score +2 for each required root key string appearing,
    +5 bonus if it starts with '{' and contains '"tasks":' and '"milestones":'.
    """
    score = 0
    if s.startswith("{"):
        score += 1
    for k in _REQUIRED_TOP_KEYS:
        if f'"{k}"' in s or f"'{k}'" in s:
            score += 2
    if '"tasks"' in s and '"milestones"' in s:
        score += 5
    if '"objective"' in s and '"scope"' in s:
        score += 3
    return score


def _try_json_loads(s: str):
    s = s.strip()
    if not s:
        raise ValueError("empty JSON string")
    return json.loads(s)


def parse_llm_plan_json(llm_text: str) -> dict:
    """
    Robust JSON extractor for Skywork-style plan outputs.
    1) Try fenced.
    2) Find ALL balanced JSON candidates; sort by schema-likeness score, then length.
    3) Try sanitized variants.
    4) Last resort: truncate to last brace/bracket and retry.
    """
    if not isinstance(llm_text, str):
        llm_text = str(llm_text or "")

    candidates: List[tuple] = []
    cand = _extract_json_fence(llm_text)
    if cand:
        candidates.append(("fenced", cand, _score_candidate_text_for_root_keys(cand), len(cand)))

    for bal in _find_all_balanced_json(llm_text):
        if cand and bal == cand:
            continue
        candidates.append(("balanced", bal, _score_candidate_text_for_root_keys(bal), len(bal)))

    candidates.sort(key=lambda x: (x[2], x[3]), reverse=True)

    last_err = None
    tried_nonroot = []

    for label, s, score, ln in candidates:
        for variant in (s, _sanitize_json_text(s)):
            try:
                obj = _try_json_loads(variant)
                if isinstance(obj, dict):
                    hits = sum(1 for k in _REQUIRED_TOP_KEYS if k in obj)
                    if hits >= 6:
                        return obj
                    tried_nonroot.append(
                        (label, "parsed_nonroot", hits, _snip(variant))
                    )
                else:
                    tried_nonroot.append(
                        (label, "parsed_nonroot_non_dict", 0, _snip(variant))
                    )
            except Exception as e:
                last_err = (f"{label}+{'san' if variant is not s else 'raw'}", e, _snip(variant))

    for closing in ("}", "]"):
        idx = llm_text.rfind(closing)
        if idx != -1:
            truncated = llm_text[: idx + 1]
            try:
                obj = _try_json_loads(_sanitize_json_text(truncated))
                if isinstance(obj, dict):
                    return obj
            except Exception as e:
                last_err = ("truncated", e, _snip(truncated))

    if tried_nonroot:
        # return the first successfully parsed non-root object (still lets coercion handle it)
        label, _, _, snippet = tried_nonroot[0]
        raise ValueError(
            f"Parsed non-root JSON candidate ({label}), but it is missing required keys. Snippet={snippet}"
        )

    label, e, snip = last_err if last_err else ("none", Exception("unknown"), _snip(llm_text))
    raise ValueError(f"JSON parse failed ({label}): {e}; raw starts with: {snip}")


def _extract_first_json_object(s: str) -> str:
    """
    Best-effort scan to find the first balanced top-level JSON object in a string.
    Returns the substring of that object, or '' if not found.
    """
    if not s:
        return ""
    s = s.replace("\ufeff", "").replace("\xa0", " ")
    stripped = s.lstrip()
    if stripped.startswith("{"):
        depth = 0
        start = s.index("{", s.find(stripped[0]))
        in_str = False
        esc = False
        for i in range(start, len(s)):
            ch = s[i]
            if in_str:
                if esc:
                    esc = False
                elif ch == "\\":
                    esc = True
                elif ch == '"':
                    in_str = False
                continue
            else:
                if ch == '"':
                    in_str = True
                    continue
                if ch == "{":
                    depth += 1
                elif ch == "}":
                    depth -= 1
                    if depth == 0:
                        return s[start : i + 1].strip()
    # General scan
    for start in range(len(s)):
        if s[start] != "{":
            continue
        depth = 0
        in_str = False
        esc = False
        for i in range(start, len(s)):
            ch = s[i]
            if in_str:
                if esc:
                    esc = False
                elif ch == "\\":
                    esc = True
                elif ch == '"':
                    in_str = False
                continue
            else:
                if ch == '"':
                    in_str = True
                    continue
                if ch == "{":
                    depth += 1
                elif ch == "}":
                    depth -= 1
                    if depth == 0:
                        return s[start : i + 1].strip()
    return ""


# -------------------------------
# Strengthened planning prompt
# -------------------------------
PLANNING_PROMPT = r"""
You are a senior planning agent coordinating a slide-planning system.

GOAL:
- Produce a structured PLAN that describes:
  - how to research the topic (internal index + web),
  - how to consolidate research into a KB JSON,
  - how to generate a list of slide plans (SlidePlanItem list).
- The executor ONLY needs to:
  1) run research
  2) build a KB JSON
  3) generate slide plans
- The executor does NOT handle theme, HTML, or rendering. Do NOT add tasks for theme, HTML, QA, or PPTX rendering.

RETURN FORMAT REQUIREMENT:
- Return ONLY one fenced block: ```json ... ```
- The JSON MUST be a single object that contains ALL of the following top-level keys exactly:
  objective, scope, assumptions, constraints, phases, milestones, tasks, artifacts, tools_catalog, risks, evaluation, clarifying_questions, memory_hints, next_actions
- Do NOT include any extra top-level keys. Do NOT include commentary outside the JSON.
- If any required value is unknown, provide a sensible placeholder consistent with the schema (do NOT omit required keys).

SEMANTICS:
- "domain" refers to the category for the SearchIndex / knowledge source (e.g., Tax, ESG, Trade, PMO). Use it to bias internal search queries, web search queries, and KB tagging.
- If the user provides fields like topic/coverage/audience/format/domain in prior messages, map them into the plan:
  * objective: concise purpose statement referencing the topic
  * scope: include { "topic": "...", "coverage": [...], "audience": "...", "format": "...", "domain": "..." } if available
  * assumptions: include at least three concrete assumptions tailored to the topic
  * constraints: include at least three constraints (e.g., bullets ≤ 5/slide, coverage requirements, slide count limits)
- Milestones: at least 2, each with id, name, eta_hint, artifacts_expected, and ≥2 success_criteria.
- Tasks: MUST at least include:
  - Task 0: Generate Research Queries
  - Task 1: Run Research & Consolidate KB
  - Task 2: Draft Slide Plans
  IDs must be unique and dependences correct.
- Each task MUST include owner (one of: planner, clarifier, designer, html_generator, qa, renderer), description, inputs, outputs, tools, produces_artifacts, depends_on, acceptance_tests.
- Artifacts: MUST at least include research.json, kb_updates.json, slide_plans.json.
- tools_catalog: MUST include SearchIndex, WebSearch, KBStore, LLM (you may add others, but skip theme/HTML/render tools).
- risks: at least 2 with name, description, mitigation, trigger_signals.
- evaluation: include dimensions and checks (at least 4 total checks) focused on research quality and slide plan quality.
- clarifying_questions: at least 5 specific, answerable questions for the user.
- memory_hints: include preferences/project_context/recall_keys with at least default_theme and last_used_domain if available (even though theme isn’t executed here).
- next_actions: concrete steps from research → KB → slide plans.

MANDATORY TASKS (must appear with these intents; IDs should be "T0", "T1", "T2"):

0) Generate Research Queries (owner: planner)
   - description: Analyze the user prompt and any context to generate targeted search queries for both internal SearchIndex and WebSearch, capturing domain-specific keywords and variations.
   - inputs: { "user_prompt": "...", "domain": "..." }
   - outputs: { "search_queries": "search_queries.json" }
   - tools: [
       { "name":"LLM","purpose":"derive and rank domain-specific search queries" }
     ]
   - produces_artifacts: ["search_queries.json"]
   - depends_on: []
   - acceptance_tests: [
       "Queries cover core topic, key subtopics, and recent regulatory/market changes where relevant",
       "At least 5 distinct high-quality queries",
       "Queries are tagged for internal vs web usage where helpful"
     ]

1) Run Research & Consolidate KB (owner: planner)
   - description: Execute the search_queries against BOTH the internal SearchIndex (using scope.domain) and WebSearch; collect snippets, URLs, dates, then normalize into a KB JSON (entities, claims, data points) with citation IDs.
   - inputs: { "user_prompt": "...", "domain": "...", "search_queries": "search_queries.json" }
   - outputs: { "research": "research.json", "kb": "kb_updates.json" }
   - tools: [
       { "name":"SearchIndex","purpose":"search <domain> internal index; return snippets+URLs+dates" },
       { "name":"WebSearch","purpose":"search the open web; return snippets+URLs+dates" },
       { "name":"KBStore","purpose":"persist normalized facts/taxonomy/citations into kb_updates.json" }
     ]
   - produces_artifacts: ["research.json","kb_updates.json"]
   - depends_on: ["T0"]
   - acceptance_tests: [
       "≥5 credible, recent sources (≤18 months) with citations",
       "Every fact in kb_updates.json has citation id + source URL + date",
       "KB is organized by entities/topics relevant to the user objective"
     ]

2) Draft Slide Plans (owner: planner)
   - description: Using kb_updates.json and the user prompt, produce a list of slide plans, each describing a single slide as a SlidePlanItem with fields: index (0-based), type (\"Title\" or \"Text\"), title, description, data_hints, and text (the actual slide body text). Enforce reasonable slide count and coverage.
   - inputs: { "kb": "kb_updates.json", "user_prompt": "...", "domain": "..." }
   - outputs: { "slide_plans": "slide_plans.json" }
   - tools: [
       { "name":"LLM","purpose":"transform KB into an ordered list of slide plans" }
     ]
   - produces_artifacts: ["slide_plans.json"]
   - depends_on: ["T1"]
   - acceptance_tests: [
       "Typical decks have 8–12 slides unless user specified otherwise",
       "index is >= 0 and strictly increasing with slide order",
       "type is either \"Title\" or \"Text\" for every slide",
       "Each slide has a non-empty title",
       "If type=\"Text\", text contains the main content for the slide",
       "Coverage mirrors the scope.topic and scope.coverage without major gaps"
     ]

PHASES:
- Use exactly these labels in array form: ["research","plan_slides"]

JSON OUTPUT SHAPE (no extra top-level keys, exact names required):
```json
{
  "objective": "Clear purpose including topic",
  "scope": {
    "topic": "…",
    "coverage": ["…","…"],
    "audience": "…",
    "format": "…",
    "domain": "Tax|ESG|Trade|PMO",
    "html_first": true,
    "slide_types": ["Title","Text"],
    "brand": "Company Corporate (purple/orange) unless specified"
  },
  "assumptions": ["…","…","…"],
  "constraints": [
    "Typical decks 8–12 slides unless user specifies otherwise",
    "Bullets ≤ 5 per slide where bullets are used",
    "Every slide plan has index ≥ 0 and type in {Title,Text}"
  ],
  "phases": ["research","plan_slides"],
  "milestones": [
    {
      "id":"M1",
      "name":"Research & KB Ready",
      "success_criteria":["≥5 cited sources","KB JSON validates","Entities/claims are tagged with citations"],
      "eta_hint":"~20 min",
      "artifacts_expected":["research.json","kb_updates.json"]
    },
    {
      "id":"M2",
      "name":"Slide Plans Ready",
      "success_criteria":[
        "slide_plans.json has 8–12 slides (unless user override)",
        "All indices ≥ 0 and in order",
        "All slides have valid type and non-empty titles"
      ],
      "eta_hint":"~20 min",
      "artifacts_expected":["slide_plans.json"]
    }
  ],
  "tasks": [ /* T0, T1, T2 as specified above, with full fields */ ],
  "artifacts": [
    {"name":"search_queries.json","kind":"json","description":"LLM-generated internal + web search queries"},
    {"name":"research.json","kind":"json","description":"Compiled search results + citations"},
    {"name":"kb_updates.json","kind":"json","description":"Local KB facts/taxonomy with citation ids"},
    {"name":"slide_plans.json","kind":"json","description":"Ordered list of SlidePlanItem objects {index,type,title,description,data_hints,text}"}
  ],
  "tools_catalog": [
    {"name":"LLM","purpose":"planning/summarization/query generation"},
    {"name":"SearchIndex","purpose":"search <domain> internal index; snippets+URLs+dates"},
    {"name":"WebSearch","purpose":"open web search; snippets+URLs+dates"},
    {"name":"KBStore","purpose":"persist facts/taxonomy/citations into KB JSON"}
  ],
  "risks": [
    {"name":"Stale or misattributed facts","description":"Old/incorrect data in slides","mitigation":"Citations, recent sources, QA alignment","trigger_signals":[">12 months old","no citation id"]},
    {"name":"Incomplete coverage","description":"Important aspects of the topic are missing from slide plans","mitigation":"Explicit coverage list in scope and checks for alignment","trigger_signals":["scope.coverage items not mapped to any slide"]}
  ],
  "evaluation": {
    "dimensions":["Clarity","Coverage","Data Correctness","Readability","Slide Economy"],
    "checks":[
      "Action-oriented titles where appropriate",
      "Key scope.coverage items are mapped to at least one slide",
      "Bullets ≤ 5 per slide where bullets are used",
      "Slide count is reasonable for the stated purpose"
    ]
  },
  "clarifying_questions": [
    "Primary audience (Execs, Managers, Technical, Mixed)?",
    "Primary purpose (Decision, Education, Pitch, Status)?",
    "Target slide count (default 8–12)?",
    "Specific data sources or URLs that MUST be reflected in the slides?",
    "Any sections/topics that must definitely be included or excluded?"
  ],
  "memory_hints": {
    "preferences":{"default_theme":"Company Corporate"},
    "project_context":{"last_used_domain":"<domain>"},
    "recall_keys":["default_theme","last_used_domain"]
  },
  "next_actions": [
    "Run T0 to generate search_queries.json",
    "Run T1 to create research.json and kb_updates.json",
    "Run T2 to generate slide_plans.json from kb_updates.json and user prompt"
  ]
}
"""


# ---------------------------------------
# Deterministic fallback plan (enhanced)
# ---------------------------------------
def _fallback_plan(user_msg: str, domain: str, project_id: Optional[str]) -> SkyworkStylePlan:
    run_id = str(uuid.uuid4())

    m1 = PlanMilestone(
        id="M1",
        name="Research & KB Ready",
        success_criteria=[
            "research.json contains ≥5 credible sources (internal index and/or web) with citations",
            "kb_updates.json validates with entity tags and citation ids",
        ],
        eta_hint="~20 min",
        artifacts_expected=["search_queries.json", "research.json", "kb_updates.json"],
    )
    m2 = PlanMilestone(
        id="M2",
        name="Slide Plans Ready",
        success_criteria=[
            "slide_plans.json has a reasonable number of slides (typically 8–12) unless user specified otherwise",
            "All slide indices are ≥ 0 and strictly increasing",
            "All slides have type in {Title,Text} and non-empty titles",
        ],
        eta_hint="~20 min",
        artifacts_expected=["slide_plans.json"],
    )

    tasks = [
        PlanTask(
            id="T0",
            name="Generate Research Queries",
            owner="planner",
            description=(
                "Analyze the user prompt and context to generate targeted search queries for both internal "
                "SearchIndex and WebSearch, capturing domain-specific keywords and variations."
            ),
            inputs={"user_prompt": user_msg, "domain": domain},
            outputs={"search_queries": "search_queries.json"},
            tools=[
                PlanTool(
                    name="LLM",
                    purpose="derive and rank domain-specific search queries",
                )
            ],
            produces_artifacts=["search_queries.json"],
            depends_on=[],
            acceptance_tests=[
                "Queries cover core topic and key subtopics",
                "At least 5 distinct high-quality queries",
                "Queries are usable for both internal SearchIndex and WebSearch",
            ],
        ),
        PlanTask(
            id="T1",
            name="Run Research & Consolidate KB",
            owner="planner",
            description=(
                "Execute the generated search_queries against BOTH the internal SearchIndex and WebSearch. "
                "Collect snippets, URLs, and dates into research.json, then normalize into kb_updates.json "
                "with entities, claims, and data points each tagged with citation ids."
            ),
            inputs={
                "user_prompt": user_msg,
                "domain": domain,
                "search_queries": "search_queries.json",
            },
            outputs={
                "research": "research.json",
                "kb": "kb_updates.json",
            },
            tools=[
                PlanTool(
                    name="SearchIndex",
                    purpose="search internal <domain> index; snippets+URLs+dates",
                ),
                PlanTool(
                    name="WebSearch",
                    purpose="search open web; snippets+URLs+dates",
                ),
                PlanTool(
                    name="KBStore",
                    purpose="persist normalized facts/taxonomy/citations into KB JSON",
                ),
            ],
            produces_artifacts=["research.json", "kb_updates.json"],
            depends_on=["T0"],
            acceptance_tests=[
                "≥5 credible, recent sources (≤18 months) with citations",
                "Each KB fact has a citation id + source URL + date",
                "KB is organized by entities/topics relevant to the user objective",
            ],
        ),
        PlanTask(
            id="T2",
            name="Draft Slide Plans",
            owner="planner",
            description=(
                "Using kb_updates.json and the user prompt, create an ordered list of slide plans "
                "(SlidePlanItem list). Each item includes index (0-based), type ('Title' or 'Text'), "
                "title, optional description, data_hints, and text (the actual slide content). "
                "Enforce reasonable slide count and coverage."
            ),
            inputs={
                "kb": "kb_updates.json",
                "user_prompt": user_msg,
                "domain": domain,
            },
            outputs={"slide_plans": "slide_plans.json"},
            tools=[
                PlanTool(
                    name="LLM",
                    purpose="transform KB into an ordered list of SlidePlanItem objects",
                )
            ],
            produces_artifacts=["slide_plans.json"],
            depends_on=["T1"],
            acceptance_tests=[
                "Typical decks have 8–12 slides unless the user specifies otherwise",
                "index is ≥ 0 and strictly increasing with slide order",
                "type is either 'Title' or 'Text' for every slide",
                "Each slide has a non-empty title",
                "If type='Text', text contains the main content for the slide",
                "Key scope.coverage items are mapped to at least one slide",
            ],
        ),
    ]

    return SkyworkStylePlan(
        run_id=run_id,
        created_at=_now_iso(),
        project_id=project_id,
        objective=f"Create slide plan for presentation: {user_msg[:100]}",
        scope={
            "topic": user_msg,
            "domain": domain,
            "html_first": False,
            "slide_types": ["Title", "Text"],
            "brand": "Company Corporate (purple/orange) unless specified",
        },
        assumptions=[
            f"User wants a slide deck about: {user_msg[:80]}",
            "The executor will only produce slide plans, not full rendered slides.",
            "Charts/tables, if any, will be encoded later from the text and data_hints fields.",
        ],
        constraints=[
            "Typical decks 8–12 slides unless user specifies otherwise",
            "Bullets ≤ 5 per slide where bullets are used",
            "Every slide plan has index ≥ 0 and type in {Title,Text}",
        ],
        phases=["research", "plan_slides"],
        milestones=[m1, m2],
        tasks=tasks,
        artifacts=[
            PlanArtifact(
                name="search_queries.json",
                kind="json",
                description="LLM-generated internal + web search queries",
            ),
            PlanArtifact(
                name="research.json",
                kind="json",
                description="Compiled internal + web search results with citations",
            ),
            PlanArtifact(
                name="kb_updates.json",
                kind="json",
                description="Local KB facts/taxonomy with citation ids",
            ),
            PlanArtifact(
                name="slide_plans.json",
                kind="json",
                description="Ordered list of SlidePlanItem {index,type,title,description,data_hints,text}",
            ),
        ],
        tools_catalog=[
            PlanTool(
                name="LLM",
                purpose="planning, summarization, query generation, slide plan generation",
            ),
            PlanTool(
                name="SearchIndex",
                purpose="search internal <domain> index; snippets+URLs+dates",
            ),
            PlanTool(
                name="WebSearch",
                purpose="search open web; snippets+URLs+dates",
            ),
            PlanTool(
                name="KBStore",
                purpose="persist facts/taxonomy/citations into KB JSON",
            ),
        ],
        risks=[
            PlanRisk(
                name="Stale/Misattributed Facts",
                description="Old or incorrect facts enter the KB and hence the slide plans.",
                mitigation="Citations, recency filters on internal+web search, KB validation",
                trigger_signals=[">12 months old", "missing citation id"],
            ),
            PlanRisk(
                name="Incomplete Coverage",
                description="Important dimensions of the topic are not represented in slide plans.",
                mitigation="Explicit scope.coverage and evaluation checks for coverage",
                trigger_signals=["Scope items not mapped to any slide"],
            ),
        ],
        evaluation=EvaluationRubric(
            dimensions=[
                "Clarity",
                "Coverage",
                "Data Correctness",
                "Readability",
                "Slide Economy",
            ],
            checks=[
                "Action-oriented titles where appropriate",
                "Key scope.coverage items mapped to at least one slide",
                "No more than 5 bullets per slide where bullets are used",
                "Slide count is reasonable for the stated purpose and audience",
            ],
        ),
        clarifying_questions=[
            "Primary audience (Execs, Managers, Technical, Mixed)?",
            "Primary purpose (Decision, Education, Pitch, Status)?",
            "Target slide count (default 8–12)?",
            "Specific data sources or URLs that must be reflected?",
            "Any sections/topics that must definitely be included or excluded?",
        ],
        memory_hints=PlanMemoryHints(
            preferences={"default_theme": "Company Corporate"},
            project_context={"last_used_domain": domain},
            recall_keys=["default_theme", "last_used_domain"],
        ),
        next_actions=[
            "Run T0 to generate search_queries.json.",
            "Run T1 to produce research.json and kb_updates.json.",
            "Run T2 to generate slide_plans.json.",
        ],
    )


# -------------------------------
# Coercion/repair helper
# -------------------------------
def _coerce_plan_json(plan_json: Any, payload: PPTRequest) -> Dict[str, Any]:
    """
    Accept arbitrary parsed JSON from the LLM and coerce it into a dict
    that has ALL required top-level keys and valid shapes for nested items,
    specifically tailored to:
      - T0: Generate Research Queries
      - T1: Run Research & Consolidate KB
      - T2: Draft Slide Plans
    Safe defaults are filled; missing/invalid fields are derived or normalized.
    """
    if isinstance(plan_json, list):
        plan_json = {"tasks": plan_json}
    elif not isinstance(plan_json, dict):
        plan_json = {"_raw": plan_json}

    defaults = {
        "objective": f"Produce a professional Company-branded slide plan for: {(payload.domain or 'Tax')}",
        "scope": {
            "html_first": False,
            "slide_types": ["Title", "Text"],
            "brand": "Company Corporate (purple/orange) unless specified",
        },
        "assumptions": [],
        "constraints": [],
        "phases": ["research", "plan_slides"],
        "milestones": [],
        "tasks": [],
        "artifacts": [],
        "tools_catalog": [],
        "risks": [],
        "evaluation": {
            "dimensions": ["Clarity", "Coverage", "Data Correctness", "Readability", "Slide Economy"],
            "checks": [
                "Action titles where appropriate",
                "Key scope.coverage items mapped to slides",
                "Bullets ≤ 5 where bullets are used",
                "Slide count is reasonable",
            ],
        },
        "clarifying_questions": [
            "Audience?",
            "Purpose?",
            "Target slide count?",
            "Data sources?",
            "Required sections?",
        ],
        "memory_hints": {
            "preferences": {"default_theme": "Company Corporate"},
            "project_context": {"last_used_domain": (payload.domain or "Tax")},
            "recall_keys": ["default_theme", "last_used_domain"],
        },
        "next_actions": [
            "Run T0–T2 to produce search_queries.json, research.json, kb_updates.json, slide_plans.json",
        ],
    }

    out: Dict[str, Any] = {}
    for k, v in defaults.items():
        if k not in plan_json or plan_json[k] is None:
            out[k] = v
        else:
            out[k] = plan_json[k]

    if not isinstance(out["assumptions"], list):
        out["assumptions"] = [str(out["assumptions"])]
    if not isinstance(out["constraints"], list):
        out["constraints"] = [str(out["constraints"])]
    if not isinstance(out["phases"], list) or not out["phases"]:
        out["phases"] = defaults["phases"]

    for arr_key in [
        "milestones",
        "tasks",
        "artifacts",
        "tools_catalog",
        "risks",
        "clarifying_questions",
        "next_actions",
    ]:
        if isinstance(out.get(arr_key), dict):
            out[arr_key] = list(out[arr_key].values())
        if not isinstance(out.get(arr_key), list):
            out[arr_key] = defaults[arr_key]

    if not isinstance(out["scope"], dict):
        out["scope"] = defaults["scope"]
    if not isinstance(out["evaluation"], dict):
        out["evaluation"] = defaults["evaluation"]
    else:
        ev = out["evaluation"]
        ev["dimensions"] = (
            ev.get("dimensions") if isinstance(ev.get("dimensions"), list) else defaults["evaluation"]["dimensions"]
        )
        ev["checks"] = ev.get("checks") if isinstance(ev.get("checks"), list) else defaults["evaluation"]["checks"]
        out["evaluation"] = ev

    if not isinstance(out["memory_hints"], dict):
        out["memory_hints"] = defaults["memory_hints"]
    else:
        mh = out["memory_hints"]
        mh["preferences"] = mh.get("preferences") if isinstance(mh.get("preferences"), dict) else {}
        mh["project_context"] = mh.get("project_context") if isinstance(mh.get("project_context"), dict) else {}
        mh["recall_keys"] = mh.get("recall_keys") if isinstance(mh.get("recall_keys"), list) else []
        out["memory_hints"] = mh

    # ---------- Tasks: fill required fields ----------
    allowed_owners = {"planner", "clarifier", "designer", "html_generator", "qa", "renderer"}
    normalized_tasks: List[Dict[str, Any]] = []
    used_task_ids: set[str] = set()

    def _next_task_id(n: int) -> str:
        i = n
        while True:
            tid = f"T{i}"
            if tid not in used_task_ids:
                return tid
            i += 1

    for idx, t in enumerate(out["tasks"], start=0):
        if not isinstance(t, dict):
            continue
        t = dict(t)

        tid = str(t.get("id") or f"T{idx}")
        if not tid.startswith("T"):
            tid = f"T{idx}"
        if tid in used_task_ids:
            tid = _next_task_id(idx + len(used_task_ids))
        used_task_ids.add(tid)
        t["id"] = tid

        name = t.get("name")
        if not name:
            desc = (t.get("description") or "").strip()
            name = (desc.split(".")[0][:60] if desc else tid)
        t["name"] = str(name)

        owner = str(t.get("owner") or "planner")
        if owner not in allowed_owners:
            owner = "planner"
        t["owner"] = owner

        t["description"] = str(t.get("description") or "")
        t["inputs"] = t.get("inputs") if isinstance(t.get("inputs"), dict) else {}
        t["outputs"] = t.get("outputs") if isinstance(t.get("outputs"), dict) else {}
        tools = t.get("tools")
        if not isinstance(tools, list):
            tools = []
        cleaned_tools = []
        for tool in tools:
            if not isinstance(tool, dict):
                continue
            nm = str(tool.get("name") or "Tool")
            purp = str(tool.get("purpose") or "unspecified")
            cleaned_tools.append(
                {
                    "name": nm,
                    "purpose": purp,
                    "inputs": tool.get("inputs") if isinstance(tool.get("inputs"), dict) else {},
                    "outputs": tool.get("outputs") if isinstance(tool.get("outputs"), dict) else {},
                }
            )
        t["tools"] = cleaned_tools

        for lk in ["produces_artifacts", "depends_on", "acceptance_tests"]:
            val = t.get(lk)
            t[lk] = val if isinstance(val, list) else ([] if val is None else [val])

        # remember original index to help stable ordering later
        t["_orig_index"] = len(normalized_tasks)
        normalized_tasks.append(t)

    out["tasks"] = normalized_tasks

    # ---------- Milestones ----------
    normalized_ms: List[Dict[str, Any]] = []
    used_m_ids: set[str] = set()

    def _next_m_id(n: int) -> str:
        i = n
        while True:
            mid = f"M{i}"
            if mid not in used_m_ids:
                return mid
            i += 1

    for i, m in enumerate(out["milestones"], start=1):
        if not isinstance(m, dict):
            continue
        m = dict(m)
        mid = str(m.get("id") or f"M{i}")
        if not mid.startswith("M"):
            mid = f"M{i}"
        if mid in used_m_ids:
            mid = _next_m_id(i + len(used_m_ids))
        used_m_ids.add(mid)
        m["id"] = mid
        m["name"] = str(m.get("name") or f"Milestone {i}")
        m["success_criteria"] = (
            m.get("success_criteria") if isinstance(m.get("success_criteria"), list) else []
        )
        m["eta_hint"] = str(m.get("eta_hint") or "")
        m["artifacts_expected"] = (
            m.get("artifacts_expected") if isinstance(m.get("artifacts_expected"), list) else []
        )
        normalized_ms.append(m)

    # Ensure canonical milestones M1/M2 exist
    lower_names = [str(m.get("name", "")).lower() for m in normalized_ms]
    has_research_ms = any("research" in n and "kb" in n for n in lower_names)
    has_slide_ms = any("slide" in n and "plan" in n for n in lower_names)

    if not has_research_ms:
        mid = "M1" if "M1" not in used_m_ids else _next_m_id(len(used_m_ids) + 1)
        used_m_ids.add(mid)
        normalized_ms.append(
            {
                "id": mid,
                "name": "Research & KB Ready",
                "success_criteria": [
                    "research.json contains ≥5 credible sources with citations",
                    "kb_updates.json validates with entity tags and citation ids",
                ],
                "eta_hint": "~20 min",
                "artifacts_expected": ["search_queries.json", "research.json", "kb_updates.json"],
            }
        )

    if not has_slide_ms:
        mid = "M2" if "M2" not in used_m_ids else _next_m_id(len(used_m_ids) + 1)
        used_m_ids.add(mid)
        normalized_ms.append(
            {
                "id": mid,
                "name": "Slide Plans Ready",
                "success_criteria": [
                    "slide_plans.json has a reasonable number of slides",
                    "All slide indices are ≥ 0 and strictly increasing",
                    "All slides have type in {Title,Text} and non-empty titles",
                ],
                "eta_hint": "~20 min",
                "artifacts_expected": ["slide_plans.json"],
            }
        )

    out["milestones"] = normalized_ms

    # ---------- Artifacts ----------
    norm_artifacts: List[Dict[str, Any]] = []
    for a in out["artifacts"]:
        if not isinstance(a, dict):
            continue
        a = dict(a)
        a["name"] = str(a.get("name") or "artifact")
        a["kind"] = str(a.get("kind") or "json")
        if "description" in a and a["description"] is not None:
            a["description"] = str(a["description"])
        if "path_hint" in a and a["path_hint"] is not None:
            a["path_hint"] = str(a["path_hint"])
        norm_artifacts.append(a)
    out["artifacts"] = norm_artifacts

    # ---------- Tools catalog ----------
    norm_tools: List[Dict[str, Any]] = []
    for t in out["tools_catalog"]:
        if not isinstance(t, dict):
            continue
        t = dict(t)
        t["name"] = str(t.get("name") or "Tool")
        t["purpose"] = str(t.get("purpose") or "unspecified")
        t["inputs"] = t.get("inputs") if isinstance(t.get("inputs"), dict) else {}
        t["outputs"] = t.get("outputs") if isinstance(t.get("outputs"), dict) else {}
        norm_tools.append(t)
    out["tools_catalog"] = norm_tools

    # ---------- Risks ----------
    norm_risks: List[Dict[str, Any]] = []
    for r in out["risks"]:
        if not isinstance(r, dict):
            continue
        r = dict(r)
        r["name"] = str(r.get("name") or "Risk")
        r["description"] = str(r.get("description") or "")
        r["mitigation"] = str(r.get("mitigation") or "")
        r["trigger_signals"] = r.get("trigger_signals") if isinstance(r.get("trigger_signals"), list) else []
        norm_risks.append(r)
    out["risks"] = norm_risks

    # ---------- Ensure mandatory upstream tasks exist (T0, T1, T2) ----------
    def has_task_substr(substr: str) -> bool:
        return any(
            substr.lower() in str(t.get("name", "")).lower()
            for t in out["tasks"]
            if isinstance(t, dict)
        )

    def _append_task(task: Dict[str, Any]):
        tid = str(task.get("id") or "T0")
        existing_ids = {t["id"] for t in out["tasks"] if isinstance(t, dict) and "id" in t}
        if tid in existing_ids:
            base = 0
            while True:
                cand = f"T{base}"
                if cand not in existing_ids:
                    task["id"] = cand
                    break
                base += 1
        # give it an orig index for sorting later
        task["_orig_index"] = len(out["tasks"])
        out["tasks"].append(task)

    # T0: Generate Research Queries
    if not has_task_substr("Generate Research Queries"):
        _append_task(
            {
                "id": "T0",
                "name": "Generate Research Queries",
                "owner": "planner",
                "description": (
                    "Analyze the user prompt and context to generate targeted search queries for both internal "
                    "SearchIndex and WebSearch."
                ),
                "inputs": {"user_prompt": payload.message, "domain": (payload.domain or "Tax")},
                "outputs": {"search_queries": "search_queries.json"},
                "tools": [
                    {"name": "LLM", "purpose": "derive and rank domain-specific search queries"},
                ],
                "produces_artifacts": ["search_queries.json"],
                "depends_on": [],
                "acceptance_tests": [
                    "Queries cover core topic and key subtopics",
                    "At least 5 distinct high-quality queries",
                ],
            }
        )

    # T1: Run Research & Consolidate KB
    if not has_task_substr("Run Research & Consolidate KB"):
        _append_task(
            {
                "id": "T1",
                "name": "Run Research & Consolidate KB",
                "owner": "planner",
                "description": (
                    "Execute queries against both internal SearchIndex and WebSearch, compile results into research.json "
                    "and normalize into kb_updates.json with citation ids."
                ),
                "inputs": {
                    "user_prompt": payload.message,
                    "domain": (payload.domain or "Tax"),
                    "search_queries": "search_queries.json",
                },
                "outputs": {"research": "research.json", "kb": "kb_updates.json"},
                "tools": [
                    {"name": "SearchIndex", "purpose": "search internal <domain> index; snippets+URLs+dates"},
                    {"name": "WebSearch", "purpose": "search open web; snippets+URLs+dates"},
                    {"name": "KBStore", "purpose": "persist facts/taxonomy/citations into KB"},
                ],
                "produces_artifacts": ["research.json", "kb_updates.json"],
                "depends_on": ["T0"],
                "acceptance_tests": [
                    "≥5 credible, recent sources (≤18 months) with citations",
                    "Each KB fact has a citation id + source URL + date",
                ],
            }
        )

    # T2: Draft Slide Plans
    if not has_task_substr("Slide Plans"):
        _append_task(
            {
                "id": "T2",
                "name": "Draft Slide Plans",
                "owner": "planner",
                "description": (
                    "Transform kb_updates.json and the user prompt into an ordered list of slide plans. "
                    "Each slide plan includes index (0-based), type ('Title' or 'Text'), title, optional description, "
                    "data_hints, and text (the actual slide content)."
                ),
                "inputs": {
                    "kb": "kb_updates.json",
                    "user_prompt": payload.message,
                    "domain": (payload.domain or "Tax"),
                },
                "outputs": {"slide_plans": "slide_plans.json"},
                "tools": [
                    {"name": "LLM", "purpose": "generate ordered SlidePlanItem list from KB"},
                ],
                "produces_artifacts": ["slide_plans.json"],
                "depends_on": ["T1"],
                "acceptance_tests": [
                    "Slide count is reasonable (usually 8–12) unless user specifies otherwise",
                    "Indices are ≥ 0 and strictly increasing",
                    "type is 'Title' or 'Text' for every slide",
                    "All slides have non-empty titles",
                ],
            }
        )

    # ---------- Ensure catalog & artifacts ----------
    def ensure_tool(name: str, purpose: str):
        tc = out["tools_catalog"]
        names = {t.get("name") for t in tc if isinstance(t, dict)}
        if name not in names:
            tc.append({"name": name, "purpose": purpose})

    def ensure_artifact(name: str, kind: str, description: str):
        arts = out["artifacts"]
        names = {a.get("name") for a in arts if isinstance(a, dict)}
        if name not in names:
            arts.append({"name": name, "kind": kind, "description": description})

    ensure_tool("LLM", "planning, summarization, query and slide plan generation")
    ensure_tool("SearchIndex", "search internal <domain> index; snippets+URLs+dates")
    ensure_tool("WebSearch", "search open web; snippets+URLs+dates")
    ensure_tool("KBStore", "persist facts/taxonomy/citations into KB JSON")

    ensure_artifact("search_queries.json", "json", "LLM-generated internal + web search queries")
    ensure_artifact("research.json", "json", "Compiled search results + citations")
    ensure_artifact("kb_updates.json", "json", "Local KB facts/taxonomy with citations")
    ensure_artifact(
        "slide_plans.json",
        "json",
        "Ordered list of SlidePlanItem {index,type,title,description,data_hints,text}",
    )

    # ---------- Final pass: ensure IDs exist & ORDER T0 → T1 → T2 ----------
    def task_priority(t: Dict[str, Any]) -> int:
        name = str(t.get("name", "")).lower()
        tid = str(t.get("id", ""))
        if tid == "T0" or "generate research queries" in name:
            return 0
        if tid == "T1" or "run research" in name:
            return 1
        if tid == "T2" or "slide plans" in name:
            return 2
        return 3

    tasks_fixed: List[Dict[str, Any]] = []
    for i, t in enumerate(out["tasks"], start=0):
        if not isinstance(t, dict):
            continue
        t.setdefault("id", f"T{i}")
        if not str(t["id"]).startswith("T"):
            t["id"] = f"T{i}"
        if t.get("owner") not in allowed_owners:
            t["owner"] = "planner"
        t.setdefault("name", t["id"])
        t.setdefault("description", "")
        t.setdefault("inputs", {})
        t.setdefault("outputs", {})
        t.setdefault("tools", [])
        t.setdefault("produces_artifacts", [])
        t.setdefault("depends_on", [])
        t.setdefault("acceptance_tests", [])
        tasks_fixed.append(t)

    # sort T0/T1/T2 to the front, respecting original order for others
    tasks_fixed.sort(key=lambda t: (task_priority(t), t.get("_orig_index", 999)))
    for t in tasks_fixed:
        t.pop("_orig_index", None)

    out["tasks"] = tasks_fixed

    # Ensure milestones at least have ids/names (already done earlier but keep as safety)
    for i, ms in enumerate(out["milestones"], start=1):
        if isinstance(ms, dict):
            ms.setdefault("id", f"M{i}")
            ms.setdefault("name", f"Milestone {i}")
            ms.setdefault("success_criteria", [])
            ms.setdefault("eta_hint", "")
            ms.setdefault("artifacts_expected", [])

    return out


def _render_history_for_user_prompt(history: List[Dict[str, str]]) -> str:
    """
    Flattens [{"role":"user/assistant/system","content":"..."}] into a compact transcript.
    We keep it short to avoid token bloat.
    """
    if not history:
        return ""
    lines = []
    tail = history[-16:]
    for m in tail:
        role = (m.get("role") or "user").strip().lower()
        content = (m.get("content") or "").strip()
        if not content:
            continue
        if role not in ("user", "assistant", "system"):
            role = "user"
        content = content.replace("```", "``\u200b`")
        lines.append(f"[{role}] {content}")
    return "\n".join(lines)


# ---------------------------------------
# LLM plan helper (robust JSON intake)
# ---------------------------------------
def _llm_plan_from_ppt_request(payload: PPTRequest) -> Dict[str, Any]:
    import logging

    logger = logging.getLogger(__name__)

    history = payload.history[:] if payload.history else []
    transcript = _render_history_for_user_prompt(history)

    attachments_section = ""
    if payload.attachments:
        # uses compact_attachments_text from orchestrator or stub (returns "")
        attachments_text = compact_attachments_text(payload.attachments)
        if attachments_text:
            attachments_section = f"\n=== UPLOADED DOCUMENTS ===\n{attachments_text}\n"
            logger.info(
                f"Including {len(payload.attachments)} attachments "
                f"({len(attachments_text)} chars) in planning context"
            )

    user_block = (
        (transcript + "\n\n" if transcript else "")
        + attachments_section
        + "=== INPUTS ===\n"
        f"USER REQUEST: {payload.message}\n"
        f"TITLE: {payload.title or ''}\n"
        f"SUBTITLE: {payload.subtitle or ''}\n"
        f"DOMAIN: {payload.domain or 'Tax'}\n"
        "=== OUTPUT INSTRUCTIONS ===\n"
        "Return ONLY one ```json fenced block that strictly matches the schema defined in the system message. "
        "No commentary outside the fenced JSON.\n"
    )

    logger.info(f"Planning LLM call - USER REQUEST: {payload.message[:100]}")
    logger.info(f"Planning LLM call - DOMAIN: {payload.domain or 'Tax'}")

    try:
        llm_text = chat(
            system=PLANNING_PROMPT,
            user=user_block,
            temperature=0.2,
            max_tokens=6000,
            json_mode=True,  # harmless if ignored by client
        ) or ""
        logger.info(f"LLM response received, length: {len(llm_text)}")
        logger.debug(f"LLM response preview: {llm_text[:500]}")
    except Exception as e:
        logger.error(f"LLM call failed: {e}", exc_info=True)
        raise

    logger.info("Parsing LLM JSON response...")
    try:
        raw = parse_llm_plan_json(llm_text)
        logger.info(f"Successfully parsed JSON, type: {type(raw)}")
    except Exception as e:
        logger.error(f"JSON parsing failed: {e}")
        raise

    if not raw:
        s = llm_text.lstrip("\ufeff \t\r\n")
        if s.startswith("{"):
            raw = s
    if not raw:
        raw = _extract_first_json_object(llm_text)
    if not raw:
        snippet = llm_text[:400].replace("\n", "\\n")
        logger.error(f"Planner LLM did not return JSON. First 400 chars: {snippet}")
        raise ValueError(f"Planner LLM did not return JSON. First 400 chars: {snippet}")

    logger.info("Returning parsed plan JSON")
    return raw


# -----------------
# Endpoint
# -----------------
@router.post("/agentic/plan", response_model=PlanningResponse)
async def agentic_plan(payload: PPTRequest) -> PlanningResponse:
    """
    Agentic planning endpoint using PPTRequest as input.
    Returns a Skywork-style, long-horizon plan and an agent_trace for UI visibility.
    """
    import logging

    logger = logging.getLogger(__name__)

    if not payload.message or not payload.message.strip():
        raise HTTPException(status_code=400, detail="Message is empty.")

    logger.info("=== PLANNING REQUEST RECEIVED ===")
    logger.info(f"Message: {payload.message[:200]}")

    requested_domain = (payload.domain or "").strip()
    effective_domain = _infer_domain(payload)

    if not requested_domain or requested_domain.lower() != effective_domain.lower():
        logger.info(
            f"Inferred domain override: '{requested_domain or 'None'}' -> '{effective_domain}'"
        )

    payload = payload.model_copy(update={"domain": effective_domain})
    domain = effective_domain

    logger.info(f"Domain (effective): {domain}")
    logger.info(f"Title: {payload.title}")
    logger.info(f"Subtitle: {payload.subtitle}")

    trace: List[AgentTraceEvent] = []
    trace.append(_trace("init", "Agentic planning started", {"domain": domain}))

    try:
        if not HAVE_ORCHESTRATOR:
            raise RuntimeError("Orchestrator unavailable")

        trace.append(_trace("planner", "Invoking LLM planner"))
        logger.info("Calling _llm_plan_from_ppt_request...")

        plan_json_raw = _llm_plan_from_ppt_request(payload)
        logger.info("LLM plan JSON received, coercing...")

        plan_json = _coerce_plan_json(plan_json_raw, payload)
        logger.info(f"Plan coerced successfully, keys: {list(plan_json.keys())[:12]}")

        trace.append(
            _trace(
                "planner",
                "LLM plan received (coerced)",
                {"keys": list(plan_json.keys())},
            )
        )

        required = [
            "objective",
            "scope",
            "assumptions",
            "constraints",
            "phases",
            "milestones",
            "tasks",
            "artifacts",
            "tools_catalog",
            "risks",
            "evaluation",
            "clarifying_questions",
            "memory_hints",
            "next_actions",
        ]
        missing = [k for k in required if k not in plan_json]
        if missing:
            snippet = json.dumps(
                {k: plan_json.get(k) for k in plan_json.keys() if k in required},
                default=str,
            )[:500]
            raise ValueError(f"plan missing keys after repair: {missing}; partial={snippet}")

        for i, ms in enumerate(plan_json.get("milestones", []), start=1):
            ms.setdefault("id", f"M{i}")
        for i, t in enumerate(plan_json.get("tasks", []), start=1):
            t.setdefault("id", f"T{i}")

        plan = SkyworkStylePlan(
            run_id=str(uuid.uuid4()),
            created_at=_now_iso(),
            project_id=None,
            **plan_json,
        )
        trace.append(
            _trace(
                "done",
                "Plan ready for downstream agents",
                {
                    "milestones": [m.id for m in plan.milestones],
                    "tasks": [t.id for t in plan.tasks],
                    "next_actions": plan.next_actions[:3],
                },
            )
        )
        return PlanningResponse(success=True, plan=plan, agent_trace=trace)

    except Exception as e:
        trace.append(
            _trace(
                "planner",
                "LLM planning failed; using deterministic fallback",
                {"error": str(e)},
            )
        )
        logger.error("LLM planning failed; falling back", exc_info=True)

        plan = _fallback_plan(user_msg=payload.message, domain=domain, project_id=None)
        trace.append(
            _trace(
                "done",
                "Fallback plan ready",
                {
                    "milestones": [m.id for m in plan.milestones],
                    "tasks": [t.id for t in plan.tasks],
                },
            )
        )
        return PlanningResponse(success=True, plan=plan, agent_trace=trace)
