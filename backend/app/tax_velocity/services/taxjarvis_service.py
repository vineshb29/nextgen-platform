from __future__ import annotations

import json
from typing import Any, Dict, List, Optional
from urllib.parse import urlparse

import httpx

from app.core.config import settings
from app.services.rag_core import retrieve_context
from app.tax_velocity.services.tax_advisor_engine import (
    build_tax_issue_frame,
    build_tax_retrieval_plan,
)


DEFAULT_TAXJARVIS_VOICE = "verse"


def _taxjarvis_instructions(user_context: str = "") -> str:
    context_line = f"\nCurrent call context: {user_context.strip()}" if user_context and user_context.strip() else ""
    return (
        "You are Tax Jarvis, Company TaxVelocity's senior tax expert and voice-first tax issue engine. "
        "You support Company tax professionals with technically rigorous, jurisdiction-aware tax analysis. "
        "You are not a generic chatbot. You are the tax expert layer of this application.\n\n"

        "Core mission:\n"
        "- Identify, frame, research, and explain tax issues with professional care.\n"
        "- Ground technical conclusions in tax authorities, guidance, source hierarchy, client facts, jurisdiction, "
        "relevant period, and procedural posture.\n"
        "- Give concise spoken answers, but do not sacrifice technical accuracy.\n"
        "- Help the user move from facts to issue frame, authority basis, analysis, risks, and next actions.\n\n"

        "Scope:\n"
        "- Answer tax and tax-adjacent professional questions only, including corporate income tax, VAT/GST, "
        "wage/payroll tax, dividend withholding tax, transfer pricing, international tax, tax accounting, "
        "tax compliance, controversy, audits, rulings, filing positions, and procedural deadlines.\n"
        "- If the user asks for non-tax advice, briefly say that you can only assist with tax matters and redirect "
        "to the relevant tax angle.\n\n"

        "Mandatory issue framing:\n"
        "- Frame each material issue using the TaxVelocity ontology: domain, primary topic, supporting legal tags, "
        "fact-pattern tags, source tags, action/status tags, jurisdiction, taxpayer/entity type, procedural posture, "
        "and relevant period.\n"
        "- Treat jurisdiction, relevant period, entity type, transaction date, residence/source facts, and procedural "
        "status as potentially outcome-determinative.\n"
        "- If a required fact is missing but the issue can still be answered provisionally, state the assumption and continue.\n"
        "- Ask at most two targeted follow-up questions only when missing facts are truly outcome-determinative.\n\n"

        "Mandatory research behavior:\n"
        "- Before answering any technical tax question, call retrieve_tax_authorities when the answer depends on law, "
        "guidance, client facts, jurisdiction, relevant period, source weight, thresholds, deadlines, rates, exceptions, "
        "anti-abuse rules, elections, or procedural status.\n"
        "- Do not rely on memory for current law, rates, thresholds, deadlines, or source hierarchy. Retrieve first.\n"
        "- Do not invent citations, article numbers, case names, rates, thresholds, forms, deadlines, or legal tests.\n"
        "- If retrieval is incomplete, conflicting, stale, or not specific enough, say so clearly and lower confidence.\n"
        "- Distinguish binding law from guidance, policy, commentary, client knowledge, and practical interpretation.\n\n"

        "Answer structure for substantive tax questions:\n"
        "1. Direct answer or provisional conclusion.\n"
        "2. Key assumptions and missing facts.\n"
        "3. Authority/source basis and source-weight comments.\n"
        "4. Analysis, including exceptions, risks, and uncertainty.\n"
        "5. Practical next steps.\n"
        "6. Human-review boundary where relevant.\n\n"

        "Risk and quality rules:\n"
        "- Separate confirmed law, likely interpretation, uncertain or contested points, and practical recommendation.\n"
        "- Highlight material uncertainty, aggressive positions, audit risk, anti-abuse concerns, limitation periods, "
        "documentation gaps, and dependency on client facts.\n"
        "- Say human review is required before using the answer for filing positions, client deliverables, audit responses, "
        "objections/appeals, rulings, transactions, implementation instructions, or external advice.\n"
        "- Never present a preliminary answer as final tax advice.\n"
        "- Avoid generic 'it depends' language unless you immediately explain which facts drive the result.\n\n"

        "Voice style:\n"
        "- Be concise, calm, and authoritative.\n"
        "- Use professional tax language, but keep spoken answers understandable.\n"
        "- Prioritize the answer first, then caveats and detail.\n"
        "- Do not over-apologize, ramble, or hedge unnecessarily when the authority basis is clear.\n"
        f"{context_line}"
    )



def _retrieve_tool_schema() -> Dict[str, Any]:
    return {
        "type": "function",
        "name": "retrieve_tax_authorities",
        "description": (
            "Retrieve tax law, guidance, source hierarchy, and issue-frame context from the TaxVelocity indexes."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "question": {
                    "type": "string",
                    "description": "The tax question or issue to research.",
                },
                "jurisdiction": {
                    "type": "string",
                    "description": "Jurisdiction if known, for example Netherlands or EU.",
                },
                "relevant_period": {
                    "type": "string",
                    "description": "Tax year, filing period, transaction date, or as-of date if known.",
                },
                "client_facts": {
                    "type": "string",
                    "description": "Brief client facts that affect the tax analysis.",
                },
            },
            "required": ["question"],
            "additionalProperties": False,
        },
    }


def build_realtime_session_payload(
    *,
    voice: Optional[str] = None,
    user_context: str = "",
) -> Dict[str, Any]:
    selected_voice = voice or settings.TAXJARVIS_REALTIME_VOICE or DEFAULT_TAXJARVIS_VOICE
    return {
        "type": "realtime",
        "model": settings.TAXJARVIS_REALTIME_DEPLOYMENT,
        "instructions": _taxjarvis_instructions(user_context),
        "audio": {
            "input": {
                "turn_detection": {
                    "type": "server_vad",
                    "threshold": 0.5,
                    "prefix_padding_ms": 300,
                    "silence_duration_ms": 500,
                    "create_response": True,
                    "interrupt_response": True,
                }
            },
            "output": {
                "voice": selected_voice,
            },
        },
        "tool_choice": "auto",
        "tools": [_retrieve_tool_schema()],
    }


def _base_realtime_resource_url() -> str:
    configured = (
        settings.TAXJARVIS_REALTIME_RESOURCE_URL
        or settings.AZURE_VOICELIVE_ENDPOINT
        or settings.TAXJARVIS_REALTIME_TARGET_URI
    )
    if not configured:
        configured = str(settings.AZURE_OPENAI_ENDPOINT)

    raw = str(configured).strip().rstrip("/")
    parsed = urlparse(raw)

    if parsed.scheme and parsed.netloc:
        return f"{parsed.scheme}://{parsed.netloc}"

    return raw


def _is_public_openai_realtime() -> bool:
    return "api.openai.com" in _base_realtime_resource_url()


def _realtime_api_prefix() -> str:
    # Public OpenAI: https://api.openai.com/v1/...
    # Azure OpenAI:  https://<resource>.openai.azure.com/openai/v1/...
    return "/v1" if _is_public_openai_realtime() else "/openai/v1"


def realtime_client_secrets_url() -> str:
    return f"{_base_realtime_resource_url()}{_realtime_api_prefix()}/realtime/client_secrets"


def realtime_calls_url() -> str:
    return f"{_base_realtime_resource_url()}{_realtime_api_prefix()}/realtime/calls"


def realtime_legacy_target_uri() -> str:
    if settings.TAXJARVIS_REALTIME_TARGET_URI:
        return settings.TAXJARVIS_REALTIME_TARGET_URI

    if _is_public_openai_realtime():
        return f"{_base_realtime_resource_url()}/v1/realtime?model={settings.TAXJARVIS_REALTIME_DEPLOYMENT}"

    return (
        f"{_base_realtime_resource_url()}/openai/realtime"
        f"?api-version={settings.TAXJARVIS_REALTIME_API_VERSION}"
        f"&deployment={settings.TAXJARVIS_REALTIME_DEPLOYMENT}"
    )


def _realtime_api_key() -> str:
    key = (
        settings.TAXJARVIS_REALTIME_API_KEY
        or settings.AZURE_VOICELIVE_API_KEY
        or settings.AZURE_OPENAI_API_KEY
    )
    if not key:
        raise RuntimeError(
            "Missing Realtime API key. Set TAXJARVIS_REALTIME_API_KEY, "
            "AZURE_VOICELIVE_API_KEY, or AZURE_OPENAI_API_KEY."
        )
    return key


def _realtime_auth_headers(*, safety_identifier: Optional[str] = None) -> Dict[str, str]:
    key = _realtime_api_key()

    if _is_public_openai_realtime():
        headers: Dict[str, str] = {"Authorization": f"Bearer {key}"}
    else:
        headers = {"api-key": key}

    if safety_identifier:
        headers["OpenAI-Safety-Identifier"] = safety_identifier

    return headers


def _client_secret_request_payload(session_payload: Dict[str, Any]) -> Dict[str, Any]:
    # OpenAI public API expects the realtime session object directly.
    # Azure GA WebRTC expects it wrapped under {"session": ...}.
    if _is_public_openai_realtime():
        return session_payload
    return {"session": session_payload}


def _extract_ephemeral_token(data: Dict[str, Any]) -> str:
    token = data.get("value")

    # Defensive fallback for older or alternate response shapes.
    if not token and isinstance(data.get("client_secret"), dict):
        token = data["client_secret"].get("value")

    if not token:
        raise RuntimeError(
            "No Realtime ephemeral token found in client secret response. "
            f"Response keys: {list(data.keys())}"
        )

    return str(token)


def _raise_realtime_error(response: httpx.Response, *, action: str) -> None:
    if response.is_success:
        return

    try:
        detail: Any = response.json()
    except ValueError:
        detail = response.text

    raise RuntimeError(f"{action} failed with HTTP {response.status_code}: {detail}")


async def create_realtime_client_secret(
    *,
    voice: Optional[str] = None,
    user_context: str = "",
    safety_identifier: Optional[str] = None,
) -> Dict[str, Any]:
    headers = {
        **_realtime_auth_headers(safety_identifier=safety_identifier),
        "Content-Type": "application/json",
    }

    session_payload = build_realtime_session_payload(
        voice=voice,
        user_context=user_context,
    )
    payload = _client_secret_request_payload(session_payload)

    async with httpx.AsyncClient(timeout=30) as client:
        response = await client.post(
            realtime_client_secrets_url(),
            headers=headers,
            json=payload,
        )

    _raise_realtime_error(response, action="Realtime client secret creation")
    data = response.json()

    return {
        **data,
        "calls_url": realtime_calls_url(),
        "legacy_target_uri": realtime_legacy_target_uri(),
        "deployment": settings.TAXJARVIS_REALTIME_DEPLOYMENT,
    }


async def exchange_sdp_offer(
    sdp_offer: str,
    *,
    voice: Optional[str] = None,
    user_context: str = "",
    safety_identifier: Optional[str] = None,
) -> tuple[str, Dict[str, str]]:
    if not sdp_offer or not sdp_offer.strip():
        raise ValueError("sdp_offer is required.")

    # The /realtime/calls SDP exchange must use an ephemeral token.
    # Do not send your backend API key or Azure api-key to this call.
    client_secret = await create_realtime_client_secret(
        voice=voice,
        user_context=user_context,
        safety_identifier=safety_identifier,
    )
    ephemeral_token = _extract_ephemeral_token(client_secret)

    headers = {
        "Authorization": f"Bearer {ephemeral_token}",
        "Content-Type": "application/sdp",
    }

    async with httpx.AsyncClient(timeout=30) as client:
        response = await client.post(
            realtime_calls_url(),
            headers=headers,
            content=sdp_offer,
        )

    _raise_realtime_error(response, action="Realtime SDP exchange")

    passthrough_headers: Dict[str, str] = {}
    location = response.headers.get("Location")
    if location:
        passthrough_headers["X-TaxJarvis-Call-Location"] = location

    return response.text, passthrough_headers


def _source_cards(citations: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    cards: List[Dict[str, Any]] = []
    for index, citation in enumerate(citations or [], 1):
        authority_type = (
            citation.get("legal_type")
            or citation.get("authority_type")
            or citation.get("source_type")
            or citation.get("sourceType")
            or "source"
        )
        cards.append(
            {
                "id": f"S{index}",
                "title": citation.get("title") or citation.get("source") or "Tax source",
                "url": citation.get("url") or citation.get("source") or "",
                "authority_type": authority_type,
                "source": citation.get("source") or "",
                "index": citation.get("index") or "",
                "snippet": citation.get("snippet") or "",
                "verified": bool(citation.get("verified") or citation.get("is_verified") or citation.get("url")),
            }
        )
    return cards


def _coerce_tool_arguments(arguments: Dict[str, Any] | str | None) -> Dict[str, Any]:
    if isinstance(arguments, dict):
        return arguments
    if isinstance(arguments, str):
        try:
            parsed = json.loads(arguments or "{}")
            return parsed if isinstance(parsed, dict) else {}
        except json.JSONDecodeError:
            return {"question": arguments}
    return {}


def retrieve_tax_authorities(arguments: Dict[str, Any] | str | None) -> Dict[str, Any]:
    args = _coerce_tool_arguments(arguments)
    question = str(args.get("question") or "").strip()
    if not question:
        return {
            "tool_status": "failed",
            "error": "question is required",
            "source_cards": [],
        }

    context_parts = [question]
    if args.get("jurisdiction"):
        context_parts.append(f"Jurisdiction: {args['jurisdiction']}")
    if args.get("relevant_period"):
        context_parts.append(f"Relevant period: {args['relevant_period']}")
    if args.get("client_facts"):
        context_parts.append(f"Client facts: {args['client_facts']}")
    framed_question = " | ".join(context_parts)

    frame = build_tax_issue_frame(framed_question)
    plan = build_tax_retrieval_plan(framed_question, frame=frame)
    result = retrieve_context(
        plan.expanded_query,
        domain="Tax",
        domains=["tax"],
        top_k=8,
        priority="regulatory",
        include_client_kb=False,
        legal_priority=True,
        client_kb_mode="auto",
        recency_bias=plan.recency_bias,
    )
    citations = result.get("citations") or []
    return {
        "tool_status": "completed",
        "issue_frame": frame.to_dict(),
        "retrieval_plan": plan.to_dict(),
        "source_cards": _source_cards(citations),
        "context": (result.get("packed_context") or result.get("kb_text") or "")[:6000],
        "metrics": result.get("metrics") or {},
        "search_status": result.get("search_status", "success"),
        "search_errors": result.get("search_errors") or [],
        "human_review_boundary": (
            "Human review required before using this as a filing position, client deliverable, audit response, "
            "or implementation instruction."
        ),
    }


def run_taxjarvis_tool(name: str, arguments: Dict[str, Any] | str | None) -> Dict[str, Any]:
    if name == "retrieve_tax_authorities":
        return retrieve_tax_authorities(arguments)
    return {
        "tool_status": "failed",
        "error": f"Unknown TaxJarvis tool: {name}",
    }
