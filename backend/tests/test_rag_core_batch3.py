from __future__ import annotations

from types import SimpleNamespace


def test_pack_context_prioritizes_scored_hits_and_preserves_mapped_citations():
    from app.services.rag_core import pack_context

    result = {
        "raw_hits": [
            {
                "document_id": "low",
                "title": "Low value",
                "_content": "Low value context that should be second.",
                "score": 0.1,
            },
            {
                "document_id": "high",
                "title": "High value",
                "_content": "High value context about dividend withholding tax.",
                "score": 0.9,
            },
        ],
        "citations": [
            {"document_id": "low", "title": "Low value source", "url": "https://example.com/low"},
            {"document_id": "high", "title": "High value source", "url": "https://example.com/high"},
        ],
    }

    packed = pack_context(result, max_chars=500)

    assert packed["packed_context"].index("High value") < packed["packed_context"].index("Low value")
    assert [citation["document_id"] for citation in packed["citations"]] == ["high", "low"]


def test_pack_context_dedupes_near_identical_chunks_and_caps_size():
    from app.services.rag_core import pack_context

    repeated = "Dutch dividend withholding tax applies to distributions under specific conditions."
    result = {
        "kb_text": f"{repeated}\n\n---\n\n{repeated}  \n\n---\n\nDifferent useful context about filing deadlines.",
        "citations": [
            {"title": "A", "url": "https://example.com/a"},
            {"title": "B", "url": "https://example.com/b"},
        ],
    }

    packed = pack_context(result, max_chars=160)

    assert packed["packed_context"].count("Dutch dividend withholding tax") == 1
    assert len(packed["packed_context"]) <= 160
    assert packed["metrics"]["source_context_blocks"] == 3
    assert packed["metrics"]["deduped_context_blocks"] == 2
    assert packed["metrics"]["raw_context_size"] == len(result["kb_text"])
    assert packed["metrics"]["packed_context_size"] == len(packed["packed_context"])
    assert packed["metrics"]["removed_duplicate_blocks"] == 1
    assert packed["metrics"]["retained_citation_count"] == len(packed["citations"])


def test_retrieve_context_normalized_cache_key_is_request_scoped(monkeypatch):
    from app.services import rag_core

    calls = []

    def fake_search_agent(**kwargs):
        calls.append(kwargs)
        return {"kb_text": "Result", "citations": []}

    monkeypatch.setattr(rag_core, "search_agent", fake_search_agent)
    request_cache = {}

    first = rag_core.retrieve_context(" Dutch WHT  ", domain="Tax", top_k=2, cache=request_cache)
    second = rag_core.retrieve_context("dutch wht", domain="Tax", top_k=2, cache=request_cache)
    third = rag_core.retrieve_context("dutch wht", domain="Tax", top_k=3, cache=request_cache)
    new_request = rag_core.retrieve_context("dutch wht", domain="Tax", top_k=2, cache={})

    assert first["cache"]["hit"] is False
    assert second["cache"]["hit"] is True
    assert third["cache"]["hit"] is False
    assert new_request["cache"]["hit"] is False
    assert len(calls) == 3


def test_retrieve_context_exact_identifier_without_evidence_returns_no_results(monkeypatch):
    from app.services import rag_core

    def fake_search_agent(**kwargs):
        return {
            "kb_text": "Broad unrelated semantic fallback result.",
            "raw_hits": [{"document_id": "doc-a", "_content": "Broad unrelated semantic fallback result."}],
            "citations": [{"document_id": "doc-a", "title": "Unrelated"}],
            "search_status": "success",
            "search_errors": [],
        }

    monkeypatch.setattr(rag_core, "search_agent", fake_search_agent)

    result = rag_core.retrieve_context("ABC-DOES-NOT-EXIST-999", domain="ESG", top_k=5, cache={})

    assert result["kb_text"] == ""
    assert result["packed_context"] == ""
    assert result["citations"] == []
    assert result["raw_hits"] == []
    assert result["search_status"] == "low_confidence_no_exact_match"
    assert result["metrics"]["low_confidence_retrieval"] is True


def test_retrieve_context_exact_identifier_with_evidence_is_preserved(monkeypatch):
    from app.services import rag_core

    def fake_search_agent(**kwargs):
        return {
            "kb_text": "ABC-DOES-NOT-EXIST-999 appears in this source.",
            "raw_hits": [
                {
                    "document_id": "doc-a",
                    "_content": "ABC-DOES-NOT-EXIST-999 appears in this source.",
                    "score": 1.0,
                }
            ],
            "citations": [{"document_id": "doc-a", "title": "Exact source"}],
        }

    monkeypatch.setattr(rag_core, "search_agent", fake_search_agent)

    result = rag_core.retrieve_context("ABC-DOES-NOT-EXIST-999", domain="ESG", top_k=5, cache={})

    assert result["citations"] == [{"document_id": "doc-a", "title": "Exact source"}]
    assert result["raw_hits"][0]["document_id"] == "doc-a"
    assert "ABC-DOES-NOT-EXIST-999" in result["packed_context"]
    assert result["metrics"]["top_score"] == 1.0


def test_search_agent_skips_rewrite_for_short_exact_queries(monkeypatch):
    from app.services import search_agent

    monkeypatch.setattr(search_agent, "_SEARCH_CACHE", {})
    rewrite_calls = []
    embedding_queries = []

    def fake_rewrite(query):
        rewrite_calls.append(query)
        return f"rewritten {query}"

    def fake_embedding(query):
        embedding_queries.append(query)
        return [0.1] * 128

    monkeypatch.setattr(search_agent, "_rewrite_query", fake_rewrite)
    monkeypatch.setattr(search_agent, "_get_embedding_cached", fake_embedding)
    monkeypatch.setattr(search_agent, "_search_hybrid", lambda *args, **kwargs: [])
    monkeypatch.setattr(search_agent, "_client_for", lambda index_name: SimpleNamespace())

    search_agent.search_agent("Article 10a", domain="Tax", top_k=1)

    assert rewrite_calls == []
    assert embedding_queries == ["Article 10a"]


def test_search_agent_marks_proxy_errors_as_infrastructure_failures():
    from app.services import search_agent

    assert search_agent._is_infrastructure_search_error(
        "Azure Search overall execution failed: Unable to connect to proxy"
    )
    assert search_agent._is_infrastructure_search_error(
        "Failed to establish a new connection: target machine actively refused it"
    )
    assert not search_agent._is_infrastructure_search_error("No semantically relevant documents found")


def test_search_agent_rewrites_substantive_queries(monkeypatch):
    from app.services import search_agent

    monkeypatch.setattr(search_agent, "_SEARCH_CACHE", {})
    rewrite_calls = []
    embedding_queries = []

    def fake_rewrite(query):
        rewrite_calls.append(query)
        return "recent Dutch dividend withholding tax rules cross-border payments"

    def fake_embedding(query):
        embedding_queries.append(query)
        return [0.1] * 128

    monkeypatch.setattr(search_agent, "_rewrite_query", fake_rewrite)
    monkeypatch.setattr(search_agent, "_get_embedding_cached", fake_embedding)
    monkeypatch.setattr(search_agent, "_search_hybrid", lambda *args, **kwargs: [])
    monkeypatch.setattr(search_agent, "_client_for", lambda index_name: SimpleNamespace())

    search_agent.search_agent(
        "What are the recent Dutch dividend withholding tax rules for cross-border payments?",
        domain="Tax",
        top_k=1,
    )

    assert len(rewrite_calls) == 1
    assert embedding_queries == ["recent Dutch dividend withholding tax rules cross-border payments"]


def test_tax_memo_keeps_distinct_legal_topics_and_prefers_packed_context(monkeypatch):
    from app.services import rag_core
    from app.services import tax_memo_generator as tmg

    monkeypatch.setattr(
        tmg,
        "extract_tax_topics_from_conversation",
        lambda *args, **kwargs: ["Article 10a VPB", "Article 10b VPB", " article 10a vpb "],
    )
    calls = []

    def fake_retrieve_context(user_query, **kwargs):
        calls.append(user_query)
        return {
            "kb_text": f"RAW {user_query}",
            "packed_context": f"PACKED {user_query}",
            "citations": [{"title": user_query, "source": user_query}],
        }

    monkeypatch.setattr(rag_core, "retrieve_context", fake_retrieve_context)

    result = tmg.enrich_context_with_kb_search(
        chat_history=[{"role": "user", "content": "memo"}],
        focus_jurisdictions=["Netherlands"],
    )

    assert calls == ["Article 10a VPB", "Article 10b VPB"]
    assert result["topics_searched"] == ["Article 10a VPB", "Article 10b VPB"]
    assert "PACKED Article 10a VPB" in result["search_results"]
    assert "RAW Article 10a VPB" not in result["search_results"]


def test_knowledge_hub_duplicate_chunks_upload_separate_documents(monkeypatch):
    from app.services import knowledge_hub_index as khi

    uploaded = []

    def fake_upload(documents):
        uploaded.extend(documents)
        return [SimpleNamespace(succeeded=True) for _ in documents]

    manager = khi.KnowledgeHubIndexManager.__new__(khi.KnowledgeHubIndexManager)
    manager._client = SimpleNamespace(upload_documents=fake_upload)
    manager._index_client = None

    monkeypatch.setattr(khi, "embed_batch", lambda texts, *, cache=True: [[1.0], [1.0]])

    assert manager.index_document_chunks(
        document_id="doc",
        chunks=["duplicate text", "duplicate text"],
        domains=["Tax"],
        uploader_id="user",
        original_filename="file.pdf",
        summary="summary",
    )

    assert [doc["chunk_id"] for doc in uploaded] == ["chunk_0", "chunk_1"]
    assert [doc["chunk_index"] for doc in uploaded] == [0, 1]
    assert uploaded[0]["id"] != uploaded[1]["id"]
