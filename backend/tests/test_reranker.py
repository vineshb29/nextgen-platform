import sys
from types import SimpleNamespace

import pytest

from app.services import reranker


def test_reranker_parses_json_order(monkeypatch):
    docs = [
        {"content": "first"},
        {"content": "second"},
        {"content": "third"},
    ]

    # Mock the LLM response to return a JSON array ordering
    def fake_chat_complete(*args, **kwargs):
        return {"choices": [{"message": {"content": "[2,1,3]"}}]}

    monkeypatch.setattr(reranker, "chat_complete", fake_chat_complete)

    out = reranker.rerank_with_llm("query", docs)
    assert out[0]["content"] == "second"
    assert out[1]["content"] == "first"
    assert out[2]["content"] == "third"


def test_reranker_quality_improves_precision(monkeypatch):
    # initial order: irrelevant items first
    docs = [
        {"id": "a", "content": "irrelevant", "relevant": False},
        {"id": "b", "content": "irrelevant2", "relevant": False},
        {"id": "c", "content": "relevant1", "relevant": True},
        {"id": "d", "content": "relevant2", "relevant": True},
    ]

    # Baseline precision@2
    baseline_top2 = docs[:2]
    baseline_precision_at_2 = sum(1 for d in baseline_top2 if d.get("relevant")) / 2

    # Mock LLM to move relevant docs to top: order [3,4,1,2]
    def fake_chat_complete(*args, **kwargs):
        return {"choices": [{"message": {"content": "[3,4,1,2]"}}]}

    monkeypatch.setattr(reranker, "chat_complete", fake_chat_complete)

    reranked = reranker.rerank_with_llm("find relevant", docs)
    top2 = reranked[:2]
    precision_at_2 = sum(1 for d in top2 if d.get("relevant")) / 2

    assert precision_at_2 > baseline_precision_at_2
