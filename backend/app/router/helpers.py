# app/router/helpers.py
from __future__ import annotations

import json
import logging
from functools import lru_cache
from typing import Any, Dict, Optional

from tenacity import retry, stop_after_attempt, wait_exponential

from app.core.config import settings
from app.core.llm_client import chat_for_purpose, _ensure_client

logger = logging.getLogger("app.router")

# ---- Config/Constants --------------------------------------------------------

ALLOWED_LABELS = {"Tax", "Unknown"}
ROUTER_DEPLOYMENT = settings.router_deployment  # falls back to BASE_MODEL

ROUTER_SYSTEM = (
    "You are a strict TaxVelocity classifier for Company. "
    "Classify supported product questions as Tax, including direct tax, indirect tax, customs, excise, "
    "environmental taxes, tax governance, tax-adjacent reporting, and tax work product drafting. "
    "Use Unknown only for clearly unrelated non-tax requests.\n"
    'Return strict JSON: {"label":"Tax|Unknown","confidence":0-1,"reason":"..."}.'
)

_KEYWORDS = {
    "Tax": [
        "vat", "transfer pricing", "withholding", "corporate tax", "cbcr",
        "permanent establishment", "tax return", "deduction", "ruling",
    ],
}


# ---- Utilities ----------------------------------------------------------------

def _obfuscate(secret: str, keep: int = 5) -> str:
    if not secret:
        return ""
    return "(set)"


def _summarize(text: str, limit: int = 160) -> str:
    compact = " ".join((text or "").split())
    return compact if len(compact) <= limit else f"{compact[:limit]}…"


def normalize_label(label: Optional[str]) -> str:
    value = (label or "").strip()
    return value if value in ALLOWED_LABELS else "Unknown"


def keywords_vote(question: str) -> Dict[str, float]:
    query = (question or "").lower()
    scores = {label: 0.0 for label in _KEYWORDS}
    for label, words in _KEYWORDS.items():
        for word in words:
            if word and word in query:
                scores[label] += 1.0

    total = sum(scores.values())
    if total == 0:
        scores["Tax"] = 1.0
        total = 1.0

    return {label: (value / total) for label, value in scores.items()}


# ---- Client factory -----------------------------------------------------------

@lru_cache(maxsize=1)
def create_router_client() -> Any:
    """
    Compatibility shim for older callers.

    Router calls now go through app.core.llm_client so the repo has one AI
    runtime. This returns the shared client for code that still imports it.
    """
    return _ensure_client()


# ---- Router call --------------------------------------------------------------

@retry(stop=stop_after_attempt(3), wait=wait_exponential(min=0.3, max=3))
def call_router(
    question: str,
    *,
    client: Optional[Any] = None,
    deployment: Optional[str] = None,
    system_prompt: Optional[str] = None,
) -> Dict[str, Any]:
    attempt = call_router.retry.statistics.get("attempt_number", 1)
    deployment_name = deployment or ROUTER_DEPLOYMENT
    prompt = system_prompt or ROUTER_SYSTEM

    if not deployment_name:
        # should never happen because settings.router_deployment falls back
        raise RuntimeError("Router deployment name is not configured.")

    preview = _summarize(question, 160)
    logger.info("Router call (attempt=%s, deployment=%s, q=%s)", attempt, deployment_name, preview)

    try:
        raw_content = chat_for_purpose(
            "router",
            system=prompt,
            user=(question or "").strip(),
            model=deployment,
            temperature=0,
            max_tokens=120,
            json_mode=True,
        )
    except Exception as exc:
        logger.exception("Router unexpected error (attempt=%s): %s: %s", attempt, type(exc).__name__, exc)
        raise

    logger.debug("Router raw content (attempt=%s): %r", attempt, raw_content)

    try:
        payload: Dict[str, Any] = json.loads(raw_content)
    except Exception as exc:
        logger.warning("Router non-JSON payload (attempt=%s): %s", attempt, _summarize(raw_content or "", 200))
        raise ValueError("Router returned non-JSON payload") from exc

    label = normalize_label(payload.get("label"))
    confidence = float(payload.get("confidence", 0.0))
    confidence = max(0.0, min(confidence, 1.0))
    reason = str(payload.get("reason") or payload.get("reasons") or "").strip()

    logger.info(
        "Router result (attempt=%s): label=%s, conf=%.3f, reason=%s",
        attempt, label, confidence, _summarize(reason, 160)
    )

    return {"label": label, "confidence": confidence, "reason": reason}
