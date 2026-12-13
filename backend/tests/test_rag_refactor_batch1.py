from __future__ import annotations

import asyncio
from types import SimpleNamespace


def _chat_response(content: str, model: str = "test-model"):
    return SimpleNamespace(
        choices=[SimpleNamespace(message=SimpleNamespace(content=content))],
        usage=SimpleNamespace(prompt_tokens=1, completion_tokens=1, total_tokens=2),
        model=model,
    )


def _embedding_response(vectors: list[list[float]]):
    return SimpleNamespace(
        data=[
            SimpleNamespace(index=idx, embedding=vector)
            for idx, vector in enumerate(vectors)
        ]
    )


class _FakeChatCompletions:
    def __init__(self, content: str = "ok"):
        self.calls: list[dict] = []
        self.content = content

    def create(self, **kwargs):
        self.calls.append(kwargs)
        return _chat_response(self.content, kwargs.get("model", "test-model"))


class _FakeEmbeddings:
    def __init__(self, fail_once: bool = False):
        self.calls: list[dict] = []
        self.fail_once = fail_once

    def create(self, **kwargs):
        self.calls.append(kwargs)
        if self.fail_once:
            self.fail_once = False
            raise RuntimeError("batch failed")
        inputs = kwargs["input"]
        if isinstance(inputs, str):
            inputs = [inputs]
        vectors = [[float(len(text)), float(idx)] for idx, text in enumerate(inputs)]
        return _embedding_response(vectors)


class _FakeOpenAIClient:
    def __init__(self, *, chat_content: str = "ok", embedding_fail_once: bool = False):
        self.chat = SimpleNamespace(completions=_FakeChatCompletions(chat_content))
        self.embeddings = _FakeEmbeddings(fail_once=embedding_fail_once)


def test_llm_client_chat_and_embed_backward_compatible(monkeypatch):
    from app.core import llm_client

    fake = _FakeOpenAIClient(chat_content="hello")
    monkeypatch.setattr(llm_client, "_ensure_client", lambda: fake)
    monkeypatch.setattr(llm_client.settings, "BASE_MODEL", "base-deployment")
    monkeypatch.setattr(llm_client.settings, "AZURE_OPENAI_EMBED_DEPLOYMENT", "embed-deployment")

    assert llm_client.chat("sys", "user", temperature=0.0, max_tokens=10) == "hello"
    assert llm_client.embed("abc") == [3.0, 0.0]

    assert fake.chat.completions.calls[0]["model"] == "base-deployment"
    assert fake.embeddings.calls[0]["model"] == "embed-deployment"


def test_llm_client_purpose_model_selection(monkeypatch):
    from app.core import llm_client

    fake = _FakeOpenAIClient(chat_content="purpose")
    monkeypatch.setattr(llm_client, "_ensure_client", lambda: fake)
    monkeypatch.setattr(llm_client.settings, "BASE_MODEL", "base-deployment")
    monkeypatch.setattr(llm_client.settings, "ROUTER_DEPLOYMENT", "router-deployment")
    monkeypatch.setattr(llm_client.settings, "MODEL_2", "model-two")
    monkeypatch.setattr(llm_client.settings, "MODEL_3", "model-three")

    assert llm_client.chat_for_purpose("router", system="s", user="u") == "purpose"
    assert llm_client.chat_for_purpose("long_generation", system="s", user="u") == "purpose"

    assert fake.chat.completions.calls[0]["model"] == "router-deployment"
    assert fake.chat.completions.calls[1]["model"] == "model-three"

    monkeypatch.setattr(llm_client.settings, "ROUTER_DEPLOYMENT", None)
    llm_client.chat_for_purpose("fast_json", system="s", user="u", json_mode=True)
    assert fake.chat.completions.calls[2]["model"] == "base-deployment"


def test_embed_batch_empty_duplicates_order_and_fallback(monkeypatch):
    from app.core import llm_client

    fake = _FakeOpenAIClient()
    monkeypatch.setattr(llm_client, "_ensure_client", lambda: fake)
    monkeypatch.setattr(llm_client.settings, "AZURE_OPENAI_EMBED_DEPLOYMENT", "embed-deployment")
    llm_client.clear_embedding_cache()

    assert llm_client.embed_batch([]) == []

    vectors = llm_client.embed_batch(["alpha", "beta", "alpha"])
    assert vectors == [[5.0, 0.0], [4.0, 1.0], [5.0, 0.0]]
    assert len(fake.embeddings.calls) == 1
    assert fake.embeddings.calls[0]["input"] == ["alpha", "beta"]

    llm_client.clear_embedding_cache()
    fallback_fake = _FakeOpenAIClient(embedding_fail_once=True)
    monkeypatch.setattr(llm_client, "_ensure_client", lambda: fallback_fake)
    vectors = llm_client.embed_batch(["one", "two", "one"], cache=False)
    assert vectors == [[3.0, 0.0], [3.0, 0.0], [3.0, 0.0]]
    assert len(fallback_fake.embeddings.calls) == 3


def test_rag_core_normalizes_packs_and_caches(monkeypatch):
    from app.tax_velocity.services import rag_core

    calls = []

    def fake_search_agent(**kwargs):
        calls.append(kwargs)
        return {
            "kb_text": "Alpha fact\n\n---\n\nAlpha fact\n\n---\n\nBeta fact",
            "citations": [
                {"title": "Alpha", "url": "https://example.com/a", "snippet": "Alpha"},
                {"title": "Alpha duplicate", "url": "https://example.com/a", "snippet": "Alpha"},
                {"title": "Beta", "url": "https://example.com/b", "snippet": "Beta"},
            ],
        }

    monkeypatch.setattr(rag_core, "search_agent", fake_search_agent)
    request_cache = {}

    first = rag_core.retrieve_context("tax query", domain="Tax", top_k=3, cache=request_cache)
    second = rag_core.retrieve_context("tax query", domain="Tax", top_k=3, cache=request_cache)

    assert len(calls) == 1
    assert first["kb_text"]
    assert first["citations"][0]["title"] == "Alpha"
    assert second["cache"]["hit"] is True

    packed = rag_core.pack_context(first, max_chars=30)
    assert packed["packed_context"].count("Alpha fact") == 1
    assert len(packed["citations"]) == 2
    assert packed["metrics"]["packed_chars"] <= 30


def test_rag_core_no_results_fallback(monkeypatch):
    from app.tax_velocity.services import rag_core

    monkeypatch.setattr(rag_core, "search_agent", lambda **kwargs: {"kb_text": "", "citations": []})

    result = rag_core.retrieve_context("missing", domain="Tax")
    assert result["kb_text"] == ""
    assert result["packed_context"] == ""
    assert result["citations"] == []
    assert result["metrics"]["no_results"] is True


def test_knowledge_hub_index_uses_batch_embeddings(monkeypatch):
    from app.tax_velocity.services import knowledge_hub_index as khi

    manager = khi.KnowledgeHubIndexManager.__new__(khi.KnowledgeHubIndexManager)
    manager._client = SimpleNamespace(upload_documents=lambda documents: [SimpleNamespace(succeeded=True) for _ in documents])
    manager._index_client = None

    calls = []

    def fake_embed_batch(texts, *, cache=True):
        calls.append(list(texts))
        return [[float(idx)] for idx, _ in enumerate(texts)]

    monkeypatch.setattr(khi, "embed_batch", fake_embed_batch)

    assert manager.index_document_chunks(
        document_id="doc",
        chunks=["same", "other", "same"],
        domains=["Tax"],
        uploader_id="user",
        original_filename="file.pdf",
        summary="summary",
    )
    assert calls == [["same", "other", "same"]]


def test_tax_memo_dedupes_topics_and_uses_rag_core(monkeypatch):
    from app.tax_velocity.services import rag_core
    from app.tax_velocity.services import tax_memo_generator as tmg

    monkeypatch.setattr(
        tmg,
        "build_tax_case_signature",
        lambda *args, **kwargs: {
            "semantic_search_query": "Dutch WHT Article 10a",
            "jurisdictions": ["Netherlands"],
            "tax_types": ["WHT"]
        },
    )
    monkeypatch.setattr(
        tmg,
        "score_prior_memo_relevance",
        lambda *args, **kwargs: {
            "relevance_score": 0.90,
            "reason": "Dutch Lux matches signature",
            "recommended_usage": "Copy reasoning only",
            "copy_protection_facts": []
        },
    )
    calls = []

    def fake_retrieve_context(user_query, **kwargs):
        calls.append(user_query)
        return {
            "kb_text": f"KB for {user_query}",
            "raw_hits": [
                {
                    "_content": "This is content from a high-matching prior case memo that scores 0.90. It is sufficiently long to pass the 100-character validation limit.",
                    "original_filename": "dutch_lux_memo_2024.docx",
                    "_source": "Knowledge Hub",
                    "id": "1"
                }
            ],
            "citations": [{"title": user_query, "source": user_query}],
        }

    monkeypatch.setattr(rag_core, "retrieve_context", fake_retrieve_context)

    result = tmg.enrich_context_with_kb_search(
        chat_history=[{"role": "user", "content": "memo"}],
        focus_jurisdictions=["Netherlands"],
        focus_tax_types=["WHT"],
    )

    assert "Dutch WHT Article 10a (uploaded document)" in calls
    assert "Dutch WHT Article 10a" in calls
    assert result["topics_searched"] == ["Dutch WHT Article 10a"]
    assert len(result["citations"]) >= 1


def test_tax_memo_async_generator_uses_sync_kb_enrichment(monkeypatch):
    from app.tax_velocity.services import tax_memo_generator as tmg

    prompts = []
    monkeypatch.setattr(
        tmg,
        "enrich_context_with_kb_search",
        lambda **kwargs: {"search_results": "SYNC KB CONTEXT", "citations": []},
    )

    def fake_chat(*, system, user, **kwargs):
        prompts.append(user)
        return "memo result"

    monkeypatch.setattr(tmg, "chat", fake_chat)

    result = asyncio.run(
        tmg.generate_tax_memo_from_conversation(
            client_name="Client",
            subject_line="Subject",
            chat_history=[{"role": "user", "content": "Question"}],
            skip_kb_enrichment=False,
        )
    )

    assert result == "memo result"
    assert "SYNC KB CONTEXT" in prompts[-1]


def test_ppt_executor_consumes_kb_text_and_citations(monkeypatch):
    from app.api.v1 import agentic_executer as executor

    def fake_search_agent(**kwargs):
        return {
            "kb_text": "Important PPT research context.",
            "citations": [
                {
                    "title": "Source title",
                    "url": "https://example.com/source",
                    "snippet": "Important snippet",
                    "source": "Source",
                }
            ],
        }

    trace = []
    monkeypatch.setattr(executor, "_search_agent", fake_search_agent)

    result = executor._search_once("query", "Tax", 5, trace)

    assert result["kb_text"] == "Important PPT research context."
    assert len(result["citations"]) == 1
    assert len(result["results"]) == 1
    assert result["results"][0]["title"] == "Source title"
