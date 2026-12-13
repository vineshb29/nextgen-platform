from __future__ import annotations


def _reset_search_agent(monkeypatch):
    from app.services import search_agent

    search_agent._SEARCH_CACHE.clear()
    search_agent._EMBED_CACHE.clear()
    monkeypatch.setattr(search_agent, "_get_knowledge_hub_index", lambda: "knowledge_hub")
    monkeypatch.setattr(search_agent, "_select_index", lambda domain: "your-search-index")
    monkeypatch.setattr(search_agent, "_rewrite_query", lambda query: query)
    monkeypatch.setattr(search_agent, "_get_embedding_cached", lambda query: None)
    monkeypatch.setattr(search_agent, "_maybe_rerank_hits", lambda query, hits: hits)
    monkeypatch.setattr(search_agent, "_compress_if_needed", lambda text, max_chars=8000: text[:max_chars])
    return search_agent


def _knowledge_hub_hit():
    return {
        "id": "chunk-1",
        "document_id": "doc-participation",
        "chunk_id": "chunk-1",
        "chunk_index": 0,
        "original_filename": "participation_exemption_test_memo.txt",
        "_title": "Dutch Participation Exemption Tax Memo",
        "_source": "",
        "_content": (
            "Participation Exemption Test Memo\n"
            "This non-sensitive test memo explains participation exemption for qualifying shareholdings."
        ),
        "@search.score": 4.5,
    }


def _regulatory_hit():
    return {
        "id": "reg-1",
        "_title": "Double Taxation Relief Provisions",
        "_source": "https://example.test/regulatory",
        "_content": "Double Taxation Relief Provisions\nBroad treaty exemption material.",
        "@search.score": 3.1,
    }


def test_uploaded_memo_query_prioritizes_knowledge_hub_and_suppresses_broad_sources(monkeypatch):
    search_agent = _reset_search_agent(monkeypatch)
    calls = []

    def fake_search_hybrid(index_name, query, *, top_k, semantic_config=None, vector=None, errors_list=None):
        calls.append(index_name)
        if index_name == "knowledge_hub":
            return [_knowledge_hub_hit()]
        return [_regulatory_hit()]

    monkeypatch.setattr(search_agent, "_search_hybrid", fake_search_hybrid)

    result = search_agent.search_agent(
        "What does the uploaded participation exemption test memo say?",
        domain="Tax",
        top_k=5,
    )

    assert calls == ["knowledge_hub"]
    assert "participation exemption" in result["kb_text"].lower()
    assert len(result["citations"]) == 1
    assert result["citations"][0]["title"] == "participation_exemption_test_memo.txt"
    assert result["citations"][0]["source_type"] == "knowledge_hub"
    assert result["citations"][0]["document_id"] == "doc-participation"
    assert "Double Taxation Relief" not in str(result["citations"])


def test_normal_tax_query_still_returns_domain_azure_sources(monkeypatch):
    search_agent = _reset_search_agent(monkeypatch)

    def fake_search_hybrid(index_name, query, *, top_k, semantic_config=None, vector=None, errors_list=None):
        if index_name == "knowledge_hub":
            return []
        return [_regulatory_hit()]

    monkeypatch.setattr(search_agent, "_search_hybrid", fake_search_hybrid)

    result = search_agent.search_agent("What are Dutch dividend withholding tax rules?", domain="Tax", top_k=3)

    assert result["citations"]
    assert result["citations"][0]["title"] == "Double Taxation Relief Provisions"
    assert result["citations"][0]["source_type"] == "azure_search"


def test_uploaded_memo_query_falls_back_to_domain_search_when_knowledge_hub_has_no_results(monkeypatch):
    search_agent = _reset_search_agent(monkeypatch)
    calls = []

    def fake_search_hybrid(index_name, query, *, top_k, semantic_config=None, vector=None, errors_list=None):
        calls.append(index_name)
        if index_name == "knowledge_hub":
            return []
        return [_regulatory_hit()]

    monkeypatch.setattr(search_agent, "_search_hybrid", fake_search_hybrid)

    result = search_agent.search_agent("What does the uploaded missing memo say?", domain="Tax", top_k=3)

    assert calls == ["knowledge_hub", "your-search-index"]
    assert result["citations"][0]["index"] == "your-search-index"


def test_research_source_normalization_preserves_knowledge_hub_metadata():
    from app.services.chat_orchestrator import normalize_sources

    sources = normalize_sources(
        None,
        [
            {
                "title": "participation_exemption_test_memo.txt",
                "source": "participation_exemption_test_memo.txt",
                "index": "knowledge_hub",
                "snippet": "This memo explains participation exemption.",
                "document_id": "doc-participation",
                "chunk_id": "chunk-1",
                "chunk_index": 0,
                "source_type": "knowledge_hub",
                "verified": True,
            }
        ],
    )

    assert sources == [
        {
            "title": "participation_exemption_test_memo.txt",
            "source": "participation_exemption_test_memo.txt",
            "index": "knowledge_hub",
            "snippet": "This memo explains participation exemption.",
            "document_id": "doc-participation",
            "chunk_id": "chunk-1",
            "chunk_index": 0,
            "source_type": "knowledge_hub",
            "sourceType": "knowledge_hub",
            "verified": True,
        }
    ]
