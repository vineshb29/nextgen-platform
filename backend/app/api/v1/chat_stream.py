from __future__ import annotations

import json
from typing import Any, AsyncGenerator, Dict, List, Optional

from fastapi import APIRouter, HTTPException, Request
from sse_starlette.sse import EventSourceResponse

from app.schemas.chat import ChatRequest
from app.services.chat_orchestrator import (
    compact_attachments_text,
    compose_combined_prompt,
    normalize_sources,
    pf_history_from_messages,
    resolve_domain,
    run_chat_pipeline_stream,
    stringify_route_meta,
)
from app.router.classify import classify as run_classify

router = APIRouter()


async def _yield_event(event: str, data: Dict[str, Any]) -> Dict[str, Any]:
    return {"event": event, "data": json.dumps(data, ensure_ascii=False)}


@router.post("/stream")
async def chat_stream(payload: ChatRequest, request: Request) -> EventSourceResponse:
    user_text = (payload.message or "").strip()
    if not user_text:
        raise HTTPException(status_code=400, detail="Message is empty.")

    import logging

    logger = logging.getLogger(__name__)
    logger.info(
        "Streaming chat request - Message length: %s, Attachments: %s",
        len(user_text),
        len(payload.attachments or []),
    )
    logger.info(
        "Research flags - web_search_enabled: %s, deep_research_enabled: %s",
        payload.web_search_enabled,
        payload.deep_research_enabled,
    )

    try:
        history_items = payload.history or []
        history_messages: List[Dict[str, Any]] = []
        for msg in history_items:
            if hasattr(msg, "model_dump"):
                history_messages.append(msg.model_dump())
            else:
                raise ValueError("History entry is missing model_dump.")
        history_messages.append({"role": "user", "content": user_text})
    except Exception:
        raise HTTPException(status_code=422, detail="Invalid chat history provided.")

    history_pf = pf_history_from_messages(history_messages)

    attachments_text = compact_attachments_text(payload.attachments) if payload.attachments else ""
    combined_prompt = compose_combined_prompt(user_text, attachments_text)

    route_meta = payload.route_meta if isinstance(payload.route_meta, dict) else {}
    final_domain: Optional[str] = None
    override = (payload.override or "").strip()

    if override and override.lower() != "auto":
        final_domain = resolve_domain(override)
        route_meta = {
            "label": final_domain,
            "confidence": 1.0,
            "reasons": "user override",
            "heuristic": final_domain,
        }
    else:
        if payload.domain:
            try:
                final_domain = resolve_domain(payload.domain)
            except HTTPException:
                final_domain = None
        if final_domain is None:
            route_decision = run_classify(user_text)
            label = route_decision.get("label") or "Tax"
            try:
                final_domain = resolve_domain(label)
            except HTTPException:
                final_domain = "Tax"
                label = "Tax"
            route_meta = stringify_route_meta(route_decision, label=final_domain)
        else:
            route_meta = stringify_route_meta(route_meta, label=final_domain)

    if not final_domain:
        final_domain = "Tax"
        route_meta = stringify_route_meta(route_meta, label=final_domain)

    async def event_generator() -> AsyncGenerator[Dict[str, Any], None]:
        assistant_chunks: List[str] = []

        yield await _yield_event(
            "status",
            {
                "stage": "evaluating_intent",
                "message": "I will interpret the request and identify the legal issue.",
            },
        )
        yield await _yield_event(
            "status",
            {
                "stage": "evaluating_intent",
                "message": "I will determine the relevant jurisdiction and scope.",
            },
        )

        if payload.deep_research_enabled or payload.web_search_enabled:
            yield await _yield_event(
                "status",
                {
                    "stage": "performing_research",
                    "message": "I will search external sources for recent updates.",
                },
            )

        yield await _yield_event(
            "status",
            {
                "stage": "analyzing_context",
                "message": "I will review the provided context and files.",
            },
        )

        try:
            (
                stream,
                research_context,
                research_sources,
                optimized_query,
                clarifying_questions,
                kb_citations,
                retrieval_plan,
            ) = await run_chat_pipeline_stream(
                domain=final_domain,
                history_pf=history_pf,
                user_text=user_text,
                combined_prompt=combined_prompt,
                attachments_text=attachments_text,
                persona=payload.persona,
                web_search_enabled=payload.web_search_enabled,
                deep_research_enabled=payload.deep_research_enabled,
                history_messages=history_messages,
                model=payload.model,
                client_context_enabled=payload.client_context_enabled,
            )

            if retrieval_plan and retrieval_plan.get("use_rag"):
                yield await _yield_event(
                    "status",
                    {
                        "stage": "analyzing_context",
                        "message": "I checked the internal index for applicable rules.",
                    },
                )
                if payload.client_context_enabled:
                    yield await _yield_event(
                        "status",
                        {
                            "stage": "analyzing_context",
                            "message": "I checked the client list context for relevant details.",
                        },
                    )
                yield await _yield_event(
                    "status",
                    {
                        "stage": "analyzing_context",
                        "message": "I prioritized the most recent applicable rules and guidance.",
                    },
                )
                yield await _yield_event(
                    "status",
                    {
                        "stage": "analyzing_context",
                        "message": "I applied legal hierarchy to weigh sources.",
                    },
                )
                yield await _yield_event(
                    "status",
                    {
                        "stage": "analyzing_context",
                        "message": "I cross-checked index results against domain context.",
                    },
                )
            else:
                yield await _yield_event(
                    "status",
                    {
                        "stage": "analyzing_context",
                        "message": "I will answer from model knowledge and the provided context.",
                    },
                )

            yield await _yield_event(
                "status",
                {
                    "stage": "generating_answer",
                    "message": "I will draft the response with legal implications.",
                },
            )
            yield await _yield_event(
                "status",
                {
                    "stage": "generating_answer",
                    "message": "I will summarize conclusions and next steps.",
                },
            )

            async for token in stream:
                if await request.is_disconnected():
                    return
                assistant_chunks.append(token)
                yield await _yield_event("final", {"delta": token})
        except Exception:  # noqa: BLE001
            logger.error("Streaming chat pipeline failed", exc_info=True)
            error_text = (
                "Sorry, I could not complete that tax analysis right now. "
                "Please try again with a shorter prompt or check the source context. "
                "The technical detail has been logged for review."
            )
            assistant_chunks = [error_text]
            yield await _yield_event("final", {"delta": error_text})
            research_context = None
            research_sources = None
            optimized_query = None
            clarifying_questions = None
            kb_citations = None
            retrieval_plan = None

        research_sources = normalize_sources(research_sources, kb_citations)

        yield await _yield_event(
            "done",
            {
                "domain": final_domain,
                "route": route_meta,
                "combined_prompt": combined_prompt,
                "attachments_text": attachments_text,
                "research_context": research_context,
                "research_sources": research_sources,
                "optimized_query": optimized_query,
                "clarifying_questions": clarifying_questions,
                "retrieval_plan": retrieval_plan,
            },
        )

    return EventSourceResponse(event_generator(), media_type="text/event-stream")

