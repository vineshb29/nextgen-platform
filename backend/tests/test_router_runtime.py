from __future__ import annotations

import importlib


def test_call_router_uses_shared_llm_runtime(monkeypatch):
    from app.router import helpers

    calls = []

    def fake_chat_for_purpose(purpose, *, system, user, model=None, temperature=0.7, max_tokens=5000, json_mode=False, **kwargs):
        calls.append(
            {
                "purpose": purpose,
                "system": system,
                "user": user,
                "model": model,
                "temperature": temperature,
                "max_tokens": max_tokens,
                "json_mode": json_mode,
            }
        )
        return '{"label":"Trade","confidence":0.82,"reason":"customs question"}'

    monkeypatch.setattr(helpers, "chat_for_purpose", fake_chat_for_purpose)

    result = helpers.call_router("How should we classify customs duties?", deployment="router-x")

    assert result == {"label": "Trade", "confidence": 0.82, "reason": "customs question"}
    assert calls[0]["purpose"] == "router"
    assert calls[0]["model"] == "router-x"
    assert calls[0]["temperature"] == 0
    assert calls[0]["json_mode"] is True


def test_classify_parse_failure_fallback(monkeypatch):
    classify = importlib.import_module("app.router.classify")

    def fake_call_router(question):
        raise ValueError("bad json")

    monkeypatch.setattr(classify, "call_router", fake_call_router)

    assert classify.classify("anything") == {
        "label": "Unknown",
        "confidence": 0.0,
        "reason": "parse-failed",
    }


def test_classify_router_error_fallback(monkeypatch):
    classify = importlib.import_module("app.router.classify")

    def fake_call_router(question):
        raise RuntimeError("network")

    monkeypatch.setattr(classify, "call_router", fake_call_router)

    result = classify.classify("anything")
    assert result["label"] == "Tax"
    assert result["confidence"] == 0.0
    assert result["reason"] == "router-error: RuntimeError"
