from __future__ import annotations

import asyncio
import shutil
import uuid
from pathlib import Path
from types import SimpleNamespace

import pytest
from fastapi import HTTPException, UploadFile


def _test_dir(name: str) -> Path:
    path = Path.cwd() / "tests" / ".kh_tmp" / f"{name}_{uuid.uuid4().hex}"
    path.mkdir(parents=True, exist_ok=True)
    return path


def _cleanup(path: Path) -> None:
    shutil.rmtree(path, ignore_errors=True)


def test_index_document_chunks_uses_embed_batch_and_keeps_duplicate_chunks(monkeypatch):
    from app.tax_velocity.services import knowledge_hub_index as khi

    uploaded = []
    embed_calls = []

    def fake_embed_batch(texts, *, cache=True):
        embed_calls.append(list(texts))
        return [[float(i)] for i, _ in enumerate(texts)]

    def fake_upload_documents(documents):
        uploaded.extend(documents)
        return [SimpleNamespace(succeeded=True, key=doc["id"], error_message=None) for doc in documents]

    manager = khi.KnowledgeHubIndexManager.__new__(khi.KnowledgeHubIndexManager)
    manager.index_name = "knowledge_hub"
    manager.vector_field_name = "contentVector"
    manager._client = SimpleNamespace(upload_documents=fake_upload_documents)
    manager._index_client = None
    manager.last_error_code = None
    manager.last_error_message = None

    monkeypatch.setattr(khi, "embed_batch", fake_embed_batch)

    ok = manager.index_document_chunks(
        document_id="doc-1",
        chunks=["duplicate chunk text", "duplicate chunk text"],
        domains=["tax"],
        uploader_id="user-1",
        original_filename="memo.pdf",
        summary="Memo summary",
    )

    assert ok is True
    assert embed_calls == [["duplicate chunk text", "duplicate chunk text"]]
    assert [doc["chunk_id"] for doc in uploaded] == ["chunk_0", "chunk_1"]
    assert [doc["chunk_index"] for doc in uploaded] == [0, 1]
    assert uploaded[0]["id"] != uploaded[1]["id"]
    assert uploaded[0]["original_filename"] == "memo.pdf"
    assert uploaded[0]["uploader_id"] == "user-1"
    assert uploaded[0]["domains"] == ["tax"]
    assert uploaded[0]["summary"] == "Memo summary"
    assert uploaded[0]["total_chunks"] == 2


def test_index_document_chunks_reports_upload_failure(monkeypatch):
    from app.tax_velocity.services import knowledge_hub_index as khi

    def fake_upload_documents(documents):
        return [SimpleNamespace(succeeded=False, key=documents[0]["id"], error_message="Index rejected document")]

    manager = khi.KnowledgeHubIndexManager.__new__(khi.KnowledgeHubIndexManager)
    manager.index_name = "knowledge_hub"
    manager.vector_field_name = "contentVector"
    manager._client = SimpleNamespace(upload_documents=fake_upload_documents)
    manager._index_client = None
    manager.last_error_code = None
    manager.last_error_message = None

    monkeypatch.setattr(khi, "embed_batch", lambda texts, *, cache=True: [[1.0] for _ in texts])

    ok = manager.index_document_chunks(
        document_id="doc-1",
        chunks=["valid chunk text"],
        domains=["tax"],
        uploader_id="user-1",
        original_filename="memo.pdf",
        summary="Memo summary",
    )

    assert ok is False
    assert manager.last_error_code == "index_upload_failed"
    assert "Azure Search failed to index" in manager.last_error_message


def test_index_document_chunks_categorizes_indexing_permission_failure(monkeypatch):
    from app.tax_velocity.services import knowledge_hub_index as khi

    def fake_upload_documents(documents):
        raise RuntimeError("403 Forbidden: key does not have permission to write documents")

    manager = khi.KnowledgeHubIndexManager.__new__(khi.KnowledgeHubIndexManager)
    manager.index_name = "knowledge_hub"
    manager.vector_field_name = "contentVector"
    manager._client = SimpleNamespace(upload_documents=fake_upload_documents)
    manager._index_client = None
    manager.last_error_code = None
    manager.last_error_message = None

    monkeypatch.setattr(khi, "embed_batch", lambda texts, *, cache=True: [[1.0] for _ in texts])

    ok = manager.index_document_chunks(
        document_id="doc-1",
        chunks=["valid chunk text"],
        domains=["tax"],
        uploader_id="user-1",
        original_filename="memo.pdf",
        summary="Memo summary",
    )

    assert ok is False
    assert manager.last_error_code == "index_permission"
    assert manager.last_error_message == "Azure Search key does not have indexing permissions."


def test_process_upload_valid_file_and_empty_text(monkeypatch):
    from app.schemas.knowledge_hub import DocumentEvaluation, Domain
    from app.tax_velocity.services import knowledge_hub_service as khs

    temp_dir = _test_dir("process")
    try:
        monkeypatch.setattr(khs, "PENDING_DOCS_DIR", temp_dir)
        monkeypatch.setattr(khs, "METADATA_FILE", temp_dir / "metadata.json")
        service = khs.KnowledgeHubService()

        monkeypatch.setattr(khs, "extract_text_from_file", lambda path, file_type: "This tax memo has enough extracted content. " * 5)
        monkeypatch.setattr(khs, "chunk_text", lambda text, chunk_size=1000, overlap=200: [("chunk one", 0, 9), ("chunk two", 10, 19)])

        async def fake_evaluate(full_text, chunks):
            return DocumentEvaluation(
                summary="Summary",
                key_insights=["Insight"],
                detected_domains=[Domain.TAX],
                confidence_score=0.9,
                chunk_count=len(chunks),
            )

        monkeypatch.setattr(service, "_evaluate_document", fake_evaluate)

        document_id, evaluation = asyncio.run(service.process_upload(b"hello", "memo.txt", "user-1"))

        assert document_id
        assert evaluation.chunk_count == 2
        detail = service.get_document_detail(document_id, "user-1")
        assert detail["filename"] == "memo.txt"
        assert detail["chunks"] == ["chunk one", "chunk two"]

        monkeypatch.setattr(khs, "extract_text_from_file", lambda path, file_type: "short")
        with pytest.raises(khs.KnowledgeHubError) as exc_info:
            asyncio.run(service.process_upload(b"hello", "empty.txt", "user-1"))
        assert exc_info.value.code == "empty_text"
    finally:
        _cleanup(temp_dir)


def test_confirm_document_uses_indexer_and_preserves_safe_failure(monkeypatch):
    from app.schemas.knowledge_hub import Domain
    from app.tax_velocity.services import knowledge_hub_service as khs

    temp_dir = _test_dir("confirm")
    try:
        monkeypatch.setattr(khs, "PENDING_DOCS_DIR", temp_dir)
        monkeypatch.setattr(khs, "METADATA_FILE", temp_dir / "metadata.json")
        service = khs.KnowledgeHubService()
        service._save_metadata(
            {
                "doc-1": {
                    "document_id": "doc-1",
                    "filename": "memo.pdf",
                    "file_size": 100,
                    "file_type": "pdf",
                    "upload_date": "2026-05-07T00:00:00",
                    "uploader_id": "user-1",
                    "status": "pending",
                    "evaluation": {
                        "summary": "Summary",
                        "key_insights": [],
                        "detected_domains": ["tax"],
                        "confidence_score": 0.8,
                        "chunk_count": 1,
                    },
                    "chunks": ["chunk one"],
                    "full_text": "chunk one",
                }
            }
        )

        calls = []

        class FakeIndexer:
            last_error_code = None
            last_error_message = None

            def index_document_chunks(self, **kwargs):
                calls.append(kwargs)
                return True

        monkeypatch.setattr(khs, "knowledge_hub_index", FakeIndexer())

        ok = asyncio.run(service.confirm_document("doc-1", "user-1", [Domain.TAX]))

        assert ok is True
        assert calls[0]["chunks"] == ["chunk one"]
        assert calls[0]["domains"] == ["tax"]
        assert service.get_document_detail("doc-1", "user-1")["status"] == "confirmed"

        service._save_metadata(
            {
                "doc-2": {
                    "document_id": "doc-2",
                    "filename": "memo.pdf",
                    "file_size": 100,
                    "file_type": "pdf",
                    "upload_date": "2026-05-07T00:00:00",
                    "uploader_id": "user-1",
                    "status": "pending",
                    "evaluation": {"summary": "Summary", "detected_domains": ["tax"], "key_insights": [], "confidence_score": 0.8, "chunk_count": 1},
                    "chunks": ["chunk one"],
                }
            }
        )

        class FailingIndexer:
            last_error_code = "index_permission"
            last_error_message = "Azure Search key does not have indexing permissions."

            def index_document_chunks(self, **kwargs):
                return False

        monkeypatch.setattr(khs, "knowledge_hub_index", FailingIndexer())

        ok = asyncio.run(service.confirm_document("doc-2", "user-1", [Domain.TAX]))

        assert ok is False
        assert service.last_error_code == "index_permission"
        assert service.last_error_message == "Azure Search key does not have indexing permissions."
    finally:
        _cleanup(temp_dir)


def test_api_upload_rejects_unsupported_and_large_files():
    from app.tax_velocity.api import knowledge_hub

    class DummyFile:
        filename = "bad.exe"

        async def read(self):
            return b"x"

    with pytest.raises(HTTPException) as exc_info:
        asyncio.run(knowledge_hub.upload_document(file=DummyFile(), user_id="user-1"))

    assert exc_info.value.status_code == 400
    assert "Unsupported file type" in exc_info.value.detail

    class LargeFile:
        filename = "memo.txt"

        async def read(self):
            return b"x" * (knowledge_hub.MAX_UPLOAD_BYTES + 1)

    with pytest.raises(HTTPException) as exc_info:
        asyncio.run(knowledge_hub.upload_document(file=LargeFile(), user_id="user-1"))

    assert exc_info.value.status_code == 413
    assert "File is too large" in exc_info.value.detail


def test_api_upload_success_returns_pending(monkeypatch):
    from app.tax_velocity.api import knowledge_hub
    from app.schemas.knowledge_hub import DocumentEvaluation, Domain

    class DummyFile:
        filename = "memo.txt"

        async def read(self):
            return b"memo content"

    async def fake_process_upload(**kwargs):
        return (
            "doc-1",
            DocumentEvaluation(
                summary="Summary",
                key_insights=[],
                detected_domains=[Domain.TAX],
                confidence_score=0.9,
                chunk_count=1,
            ),
        )

    monkeypatch.setattr(knowledge_hub.knowledge_hub_service, "process_upload", fake_process_upload)

    response = asyncio.run(knowledge_hub.upload_document(file=DummyFile(), user_id="user-1"))

    assert response.document_id == "doc-1"
    assert response.status == "pending"


def test_search_agent_can_consume_knowledge_hub_index_shape(monkeypatch):
    from app.tax_velocity.services import search_agent

    class FakeClient:
        def search(self, **kwargs):
            return [
                {
                    "id": "doc-1_chunk_0",
                    "document_id": "doc-1",
                    "chunk_id": "chunk_0",
                    "chunk_text": "Uploaded memo explains participation exemption.",
                    "original_filename": "memo.pdf",
                    "@search.score": 1.0,
                }
            ]

    monkeypatch.setattr(search_agent, "_client_for", lambda index_name: FakeClient())

    hits = search_agent._search_hybrid("knowledge_hub", "participation exemption", top_k=1, vector=None)

    assert hits[0]["_content"] == "Uploaded memo explains participation exemption."
    assert hits[0]["original_filename"] == "memo.pdf"
