from __future__ import annotations

import asyncio
import json


def _install_fake_handler(monkeypatch, pipeline):
    captured = {}

    def fake_answer(**kwargs):
        captured.update(kwargs)
        return "answer"

    async def fake_answer_stream(**kwargs):
        captured.update(kwargs)
        yield "chunk"

    monkeypatch.setitem(pipeline.HANDLERS, "Tax", fake_answer)
    monkeypatch.setitem(pipeline.HANDLERS_STREAM, "Tax", fake_answer_stream)
    return captured


def test_pipeline_flag_off_uses_search_agent_and_preserves_shape(monkeypatch):
    from app.services import pipeline

    captured = _install_fake_handler(monkeypatch, pipeline)
    search_calls = []

    monkeypatch.setattr(pipeline.settings, "BRAIN_RAG_CORE_ENABLED", False)
    monkeypatch.setattr(type(pipeline.settings), "enable_gatekeeper", property(lambda self: False))

    def fake_search_agent(*args, **kwargs):
        search_calls.append((args, kwargs))
        return {
            "kb_text": "OLD KB",
            "citations": [{"title": "Old source", "source": "old"}],
        }

    monkeypatch.setattr(pipeline, "search_agent", fake_search_agent)

    answer, search = pipeline.run_pipeline(
        query="Explain Dutch dividend withholding tax rules",
        files_context="",
        chat_history=[],
        stream=False,
        domain="Tax",
    )

    context = json.loads(captured["context_json"])
    assert answer == "answer"
    assert len(search_calls) == 1
    assert search["kb_text"] == "OLD KB"
    assert context["kb_text"] == "OLD KB"
    assert context["citations"] == [{"title": "Old source", "source": "old"}]


def test_pipeline_flag_on_uses_rag_core_packed_context(monkeypatch):
    from app.services import pipeline
    from app.services import rag_core

    captured = _install_fake_handler(monkeypatch, pipeline)
    rag_calls = []

    monkeypatch.setattr(pipeline.settings, "BRAIN_RAG_CORE_ENABLED", True)
    monkeypatch.setattr(type(pipeline.settings), "enable_gatekeeper", property(lambda self: False))

    def fake_retrieve_context(user_query, **kwargs):
        rag_calls.append((user_query, kwargs))
        return {
            "kb_text": "RAW KB",
            "packed_context": "PACKED KB",
            "citations": [{"title": "Packed source", "source": "packed"}],
            "cache": {"hit": False},
        }

    monkeypatch.setattr(rag_core, "retrieve_context", fake_retrieve_context)
    monkeypatch.setattr(pipeline, "search_agent", lambda *args, **kwargs: (_ for _ in ()).throw(AssertionError("old path used")))

    answer, search = pipeline.run_pipeline(
        query="Explain Dutch dividend withholding tax rules",
        files_context="",
        chat_history=[],
        stream=False,
        domain="Tax",
    )

    context = json.loads(captured["context_json"])
    assert answer == "answer"
    assert len(rag_calls) == 1
    assert rag_calls[0][1]["cache"] == {}
    assert search["kb_text"] == "RAW KB"
    assert search["packed_context"] == "PACKED KB"
    assert context["kb_text"] == "PACKED KB"
    assert context["citations"] == [{"title": "Packed source", "source": "packed"}]


def test_pipeline_rag_core_error_falls_back_to_search_agent(monkeypatch):
    from app.services import pipeline
    from app.services import rag_core

    captured = _install_fake_handler(monkeypatch, pipeline)
    fallback_calls = []

    monkeypatch.setattr(pipeline.settings, "BRAIN_RAG_CORE_ENABLED", True)
    monkeypatch.setattr(type(pipeline.settings), "enable_gatekeeper", property(lambda self: False))
    monkeypatch.setattr(rag_core, "retrieve_context", lambda *args, **kwargs: (_ for _ in ()).throw(RuntimeError("rag failed")))

    def fake_search_agent(*args, **kwargs):
        fallback_calls.append((args, kwargs))
        return {"kb_text": "FALLBACK KB", "citations": [{"title": "Fallback"}]}

    monkeypatch.setattr(pipeline, "search_agent", fake_search_agent)

    _, search = pipeline.run_pipeline(
        query="Explain Dutch dividend withholding tax rules",
        files_context="",
        chat_history=[],
        stream=False,
        domain="Tax",
    )

    context = json.loads(captured["context_json"])
    assert len(fallback_calls) == 1
    assert search["kb_text"] == "FALLBACK KB"
    assert search["rag_core_fallback"] is True
    assert context["kb_text"] == "FALLBACK KB"


def test_pipeline_no_results_fallback_with_rag_core(monkeypatch):
    from app.services import pipeline
    from app.services import rag_core

    captured = _install_fake_handler(monkeypatch, pipeline)
    monkeypatch.setattr(pipeline.settings, "BRAIN_RAG_CORE_ENABLED", True)
    monkeypatch.setattr(type(pipeline.settings), "enable_gatekeeper", property(lambda self: False))
    monkeypatch.setattr(
        rag_core,
        "retrieve_context",
        lambda *args, **kwargs: {"kb_text": "", "packed_context": "", "citations": []},
    )

    _, search = pipeline.run_pipeline(
        query="Explain Dutch dividend withholding tax rules",
        files_context="",
        chat_history=[],
        stream=False,
        domain="Tax",
    )

    context = json.loads(captured["context_json"])
    assert search["kb_text"] == ""
    assert search["citations"] == []
    assert context["kb_text"] == ""
    assert context["citations"] == []


def test_pipeline_stream_shape_untouched_with_rag_core(monkeypatch):
    from app.services import pipeline
    from app.services import rag_core

    _install_fake_handler(monkeypatch, pipeline)
    monkeypatch.setattr(pipeline.settings, "BRAIN_RAG_CORE_ENABLED", True)
    monkeypatch.setattr(type(pipeline.settings), "enable_gatekeeper", property(lambda self: False))
    monkeypatch.setattr(
        rag_core,
        "retrieve_context",
        lambda *args, **kwargs: {
            "kb_text": "RAW STREAM KB",
            "packed_context": "PACKED STREAM KB",
            "citations": [{"title": "Stream source"}],
        },
    )

    async def run():
        stream, merged_search, gatekeeper_json, retrieval_plan = await pipeline.run_pipeline_stream(
            query="Explain Dutch dividend withholding tax rules",
            files_context="",
            chat_history=[],
            domain="Tax",
        )
        chunks = []
        async for token in stream:
            chunks.append(token)
        return chunks, merged_search, gatekeeper_json, retrieval_plan

    chunks, merged_search, gatekeeper_json, retrieval_plan = asyncio.run(run())

    assert chunks == ["chunk"]
    assert merged_search["packed_context"] == "PACKED STREAM KB"
    assert gatekeeper_json == '{"verdict":"Good","questions":[]}'
    assert retrieval_plan["use_rag"] is True
