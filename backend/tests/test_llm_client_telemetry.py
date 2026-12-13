import pytest
from unittest.mock import MagicMock
from app.core import llm_client
from app.services import knowledge_hub_index as khi

def test_embed_batch_telemetry_and_deduplication(monkeypatch):
    # Clear cache before starting
    llm_client.clear_embedding_cache()
    
    logged_payloads = []
    def fake_log_llm_call(**kwargs):
        logged_payloads.append(kwargs)

    monkeypatch.setattr(llm_client, "_log_llm_call", fake_log_llm_call)

    # Mock raw Azure embeddings call
    called_inputs = []
    class FakeEmbeddingItem:
        def __init__(self, index, embedding):
            self.index = index
            self.embedding = embedding

    class FakeEmbeddingsResponse:
        def __init__(self, data):
            self.data = data
            self.usage = MagicMock(prompt_tokens=10, total_tokens=10)

    def fake_embeddings_create(model, input):
        called_inputs.append(input)
        # Return fake vectors for unique items
        return FakeEmbeddingsResponse([FakeEmbeddingItem(i, [0.1 * i] * 3072) for i in range(len(input))])

    fake_client = MagicMock()
    fake_client.embeddings.create = fake_embeddings_create
    monkeypatch.setattr(llm_client, "_ensure_client", lambda: fake_client)

    # 1. First call with duplicates: ["alpha", "beta", "alpha"]
    # Input has 3 items, unique count is 2 (alpha, beta). No cache hits.
    res1 = llm_client.embed_batch(["alpha", "beta", "alpha"], cache=True)
    assert len(res1) == 3
    assert res1[0] == res1[2] # alpha is equal
    assert called_inputs[-1] == ["alpha", "beta"] # duplicates not sent to Azure

    # Verify log payload
    assert len(logged_payloads) == 1
    log = logged_payloads[-1]
    assert log["operation"] == "embedding_batch"
    assert log["embedding_item_count"] == 3
    assert log["embedding_unique_count"] == 2
    assert log["embedding_duplicate_count"] == 1
    assert log["embedding_cache_hits"] == 0
    assert log["cache_hit"] is False

    # 2. Second call with cached items: ["alpha", "gamma"]
    # Input has 2 items. "alpha" is cached. "gamma" is unique and needs to be requested.
    # Cache hit count is 1.
    res2 = llm_client.embed_batch(["alpha", "gamma"], cache=True)
    assert len(res2) == 2
    assert called_inputs[-1] == ["gamma"] # only gamma requested

    log2 = logged_payloads[-1]
    assert log2["embedding_item_count"] == 2
    assert log2["embedding_unique_count"] == 1
    assert log2["embedding_duplicate_count"] == 1
    assert log2["embedding_cache_hits"] == 1
    assert log2["cache_hit"] is True


def test_chat_for_purpose_telemetry_captures_usage(monkeypatch):
    logged_payloads = []
    def fake_log_llm_call(**kwargs):
        logged_payloads.append(kwargs)

    monkeypatch.setattr(llm_client, "_log_llm_call", fake_log_llm_call)

    # Mock raw Azure completion call
    class FakeUsage:
        prompt_tokens = 50
        completion_tokens = 30
        total_tokens = 80

    class FakeChoiceMessage:
        content = "Generated chat reply"

    class FakeChoice:
        message = FakeChoiceMessage()

    class FakeChatResponse:
        choices = [FakeChoice()]
        usage = FakeUsage()

    def fake_chat_create(*args, **kwargs):
        return FakeChatResponse()

    fake_client = MagicMock()
    fake_client.chat.completions.create = fake_chat_create
    monkeypatch.setattr(llm_client, "_ensure_client", lambda: fake_client)

    system_prompt = "You are an assistant."
    user_prompt = "Hello!"
    reply = llm_client.chat_for_purpose(purpose="answer", system=system_prompt, user=user_prompt)
    
    assert reply == "Generated chat reply"
    assert len(logged_payloads) == 1
    log = logged_payloads[-1]
    assert log["operation"] == "chat"
    assert log["success"] is True
    assert log["response"] == {"prompt_tokens": 50, "completion_tokens": 30, "total_tokens": 80}
    
    # Assert sensitive content NOT logged
    assert "prompts" not in log
    assert "document" not in log
    assert "extracted" not in log
    assert "text" not in log
    assert "user" not in log
    assert "system" not in log


def test_knowledge_hub_index_uses_embed_batch(monkeypatch):
    # Verify that knowledge_hub_index calls embed_batch on the list of chunks directly
    batch_calls = []
    def fake_embed_batch(chunks, cache=True):
        batch_calls.append(chunks)
        return [[0.1] * 3072 for _ in chunks]

    monkeypatch.setattr(khi, "embed_batch", fake_embed_batch)

    # Create key-authorized search client mock
    fake_search_client = MagicMock()
    # Mock upload_documents
    fake_search_client.upload_documents = MagicMock(return_value=[MagicMock(succeeded=True)])
    
    manager = khi.KnowledgeHubIndexManager()
    manager._client = fake_search_client

    success = manager.index_document_chunks(
        document_id="doc-999",
        chunks=["chunk first text", "chunk second text"],
        domains=["Tax"],
        uploader_id="user-123",
        original_filename="sample.pdf",
        summary="Document summary text",
    )

    assert success is True
    # Ensure embed_batch was called exactly once with the list of chunks
    assert len(batch_calls) == 1
    assert batch_calls[0] == ["chunk first text", "chunk second text"]
