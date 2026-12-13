from __future__ import annotations

from app.tax_velocity.services import taxjarvis_service
from app.tax_velocity.services.taxjarvis_service import (
    build_realtime_session_payload,
    exchange_sdp_offer,
    run_taxjarvis_tool,
)


def test_realtime_session_payload_is_tax_specific_and_tool_enabled() -> None:
    payload = build_realtime_session_payload(
        voice="verse",
        user_context="Dutch PE and withholding tax call",
    )

    assert payload["model"] == "gpt-realtime-1.5"
    assert payload["audio"]["output"]["voice"] == "verse"
    assert "Tax Jarvis" in payload["instructions"]
    assert "retrieve_tax_authorities" in {tool["name"] for tool in payload["tools"]}
    assert "human review required" in payload["instructions"].lower()
    assert "Do not provide non-tax advice" in payload["instructions"]


async def test_exchange_sdp_offer_posts_sdp_with_realtime_session(monkeypatch) -> None:
    calls: list[dict] = []

    class FakeResponse:
        text = "v=0\r\ns=answer\r\n"
        headers = {"Location": "/openai/v1/realtime/calls/call_123"}

        def raise_for_status(self) -> None:
            return None

    class FakeAsyncClient:
        def __init__(self, *args, **kwargs):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return None

        async def post(self, url, **kwargs):
            calls.append({"url": url, **kwargs})
            return FakeResponse()

    monkeypatch.setattr(taxjarvis_service.httpx, "AsyncClient", FakeAsyncClient)
    monkeypatch.setattr(taxjarvis_service.settings, "TAXJARVIS_REALTIME_API_KEY", "test-key")
    monkeypatch.setattr(taxjarvis_service.settings, "TAXJARVIS_REALTIME_RESOURCE_URL", "https://example.openai.azure.com")

    answer, headers = await exchange_sdp_offer("v=0\r\ns=offer\r\n", voice="verse", user_context="VAT call")

    assert answer.startswith("v=0")
    assert headers["X-TaxJarvis-Call-Location"] == "/openai/v1/realtime/calls/call_123"
    assert len(calls) == 1
    assert calls[0]["url"] == "https://example.openai.azure.com/openai/v1/realtime/calls"
    assert calls[0]["headers"]["api-key"] == "test-key"
    files = calls[0]["files"]
    assert files["sdp"] == (None, "v=0\r\ns=offer\r\n", "application/sdp")
    session = taxjarvis_service.json.loads(files["session"][1])
    assert session["type"] == "realtime"
    assert session["model"] == "gpt-realtime-1.5"
    assert session["audio"]["output"]["voice"] == "verse"


def test_taxjarvis_retrieval_tool_uses_tax_native_plan(monkeypatch) -> None:
    calls: list[dict] = []

    def fake_retrieve_context(user_query: str, **kwargs):
        calls.append({"query": user_query, **kwargs})
        return {
            "packed_context": "Article 5 treaty text and PE agency examples.",
            "kb_text": "Article 5 treaty text and PE agency examples.",
            "citations": [
                {
                    "title": "Tax Treaty Article 5",
                    "url": "https://example.test/treaty",
                    "source": "Treaty",
                    "legal_type": "treaty",
                    "snippet": "Permanent establishment definition.",
                }
            ],
            "metrics": {"retrieval_count": 1},
        }

    monkeypatch.setattr(taxjarvis_service, "retrieve_context", fake_retrieve_context)

    result = run_taxjarvis_tool(
        "retrieve_tax_authorities",
        {
            "question": "Do we have PE risk from a Dutch dependent sales agent in 2025?",
            "jurisdiction": "Netherlands",
            "relevant_period": "2025",
        },
    )

    assert calls
    assert calls[0]["domain"] == "Tax"
    assert calls[0]["legal_priority"] is True
    assert "agency PE" in calls[0]["query"]
    assert result["issue_frame"]["primary_topic"] == "Permanent Establishment"
    assert result["source_cards"][0]["authority_type"] == "treaty"
    assert result["tool_status"] == "completed"
