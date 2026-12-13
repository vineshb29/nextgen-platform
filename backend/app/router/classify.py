# app/router/classify.py
from __future__ import annotations

from app.router.helpers import call_router


def classify(question: str) -> dict:
    try:
        return call_router(question)
    except ValueError:
        # Non-JSON or malformed response—match your previous fallback
        return {"label": "Unknown", "confidence": 0.0, "reason": "parse-failed"}
    except Exception as exc:  # noqa: BLE001
        # Hard fail on router should not break chat; default to Tax.
        return {"label": "Tax", "confidence": 0.0, "reason": f"router-error: {type(exc).__name__}"}
