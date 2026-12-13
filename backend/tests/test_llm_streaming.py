from __future__ import annotations

from types import SimpleNamespace

import pytest

from app.core import llm_client


@pytest.fixture
def anyio_backend():
    return "asyncio"


class _FakeCompletions:
    def __init__(self, chunks):
        self._chunks = chunks

    async def create(self, **_kwargs):
        async def _iter():
            for chunk in self._chunks:
                yield chunk

        return _iter()


class _FakeClient:
    def __init__(self, chunks):
        self.chat = SimpleNamespace(completions=_FakeCompletions(chunks))


def _chunk(content: str = "", finish_reason=None):
    return SimpleNamespace(
        choices=[
            SimpleNamespace(
                delta=SimpleNamespace(content=content),
                finish_reason=finish_reason,
            )
        ]
    )


@pytest.mark.anyio
async def test_async_chat_stream_raises_when_model_hits_completion_limit(monkeypatch):
    chunks = [
        _chunk("partial answer"),
        _chunk(finish_reason="length"),
    ]
    monkeypatch.setattr(llm_client, "_ensure_async_client", lambda: _FakeClient(chunks))

    stream = llm_client.async_chat_stream(system="system", user="user", max_tokens=1)

    with pytest.raises(RuntimeError) as exc_info:
        _ = [token async for token in stream]

    assert "completion token limit" in str(exc_info.value)


@pytest.mark.anyio
async def test_async_chat_stream_yields_complete_stream_on_stop(monkeypatch):
    chunks = [
        _chunk("complete "),
        _chunk("answer"),
        _chunk(finish_reason="stop"),
    ]
    monkeypatch.setattr(llm_client, "_ensure_async_client", lambda: _FakeClient(chunks))

    tokens = [
        token
        async for token in llm_client.async_chat_stream(system="system", user="user")
    ]

    assert "".join(tokens) == "complete answer"
