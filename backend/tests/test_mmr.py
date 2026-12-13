import sys
from types import SimpleNamespace

from app.services import mmr


def test_mmr_select_diversity(monkeypatch):
    # Docs cluster into two groups (fruit vs vehicle)
    docs = [
        {"id": "d1", "content": "apple", "embedding": [1.0, 0.0]},
        {"id": "d2", "content": "banana", "embedding": [0.9, 0.1]},
        {"id": "d3", "content": "car", "embedding": [0.0, 1.0]},
        {"id": "d4", "content": "truck", "embedding": [0.1, 0.9]},
    ]

    # Provide a fake embeddings module so the query embedding is known
    fake_module = SimpleNamespace(get_embeddings=lambda texts: [[1.0, 0.0] for _ in texts])
    monkeypatch.setitem(sys.modules, "app.core.embeddings", fake_module)

    selected = mmr.mmr_select("fruit query", docs, k=2, lambda_reg=0.7)

    # First selected should be from fruit cluster, second should be from vehicle cluster (diversity)
    first_ids = {"d1", "d2"}
    second_ids = {"d3", "d4"}

    assert selected[0]["id"] in first_ids
    assert selected[1]["id"] in second_ids


def test_mmr_empty_docs_returns_empty():
    assert mmr.mmr_select("q", [], k=5) == []
