from __future__ import annotations

import asyncio
import json
import logging
from concurrent.futures import ThreadPoolExecutor
from typing import AsyncGenerator, Iterator, List, Optional, Union, Dict, Any

from app.core.context_builder import build_prompt_context
from app.core.gatekeeper import evaluate_question
from app.core.config import settings
from app.domains import esg, general, pmo, tax, trade

from app.services.search_agent import search_agent
from app.tax_velocity.services.tax_advisor_engine import (
    build_tax_issue_frame,
    build_tax_retrieval_plan,
)

logger = logging.getLogger(__name__)

HANDLERS = {
    "Tax": tax.answer,
    "Trade": trade.answer,
    "ESG": esg.answer,
    "PMO": pmo.answer,
    "General": general.answer,
}
HANDLERS_STREAM = {
    "Tax": tax.answer_stream,
    "Trade": trade.answer_stream,
    "ESG": esg.answer_stream,
    "PMO": pmo.answer_stream,
    "General": general.answer_stream,
}

_executor = ThreadPoolExecutor(max_workers=4)

CLIENT_HINTS = {"client", "clients", "klant", "klanten", "portfolio", "account", "engagement"}
CLIENT_QUERY_HINTS = {
    "client list",
    "list of clients",
    "client roster",
    "client portfolio",
    "client directory",
    "client database",
    "our clients",
    "client names",
    "clients list",
}
CLIENT_DETAIL_HINTS = {
    "client details",
    "client info",
    "client information",
    "client profile",
    "client overview",
    "client background",
    "client record",
    "client data",
    "client name",
    "client names",
    "which clients",
    "who are your clients",
}
IMPACT_HINTS = {"impact", "affect", "exposure", "implication", "risk", "material"}
REG_HINTS = {
    "regulation",
    "law",
    "case law",
    "case-law",
    "ecli",
    "jurisprudence",
    "precedent",
    "statute",
    "kennisgroep",
    "guidance",
    "ruling",
    "directive",
    "act",
    "policy",
}
LEGAL_PRIORITY_HINTS = {
    "statute",
    "regulation",
    "directive",
    "case law",
    "case-law",
    "court",
    "ruling",
    "ecli",
    "act",
    "article",
    "section",
    "code",
}
RECENCY_HINTS = {
    "latest",
    "recent",
    "current",
    "updated",
    "effective",
    "as of",
    "new",
    "2023",
    "2024",
    "2025",
    "2026",
}
HISTORICAL_HINTS = {
    "historical",
    "previous",
    "older",
    "past",
    "prior",
    "former",
    "as of",
    "before",
    "archived",
}
CITATION_HINTS = {
    "source",
    "sources",
    "citation",
    "citations",
    "reference",
    "references",
    "case law",
    "case-law",
    "ruling",
    "ecli",
    "authority",
}
SECTOR_HINTS = {"sector", "industry"}


def _detect_retrieval_plan(query: str, domain: str) -> tuple[List[str], Dict[str, Any]]:
    q = (query or "").lower()
    wants_clients = any(term in q for term in CLIENT_HINTS)
    wants_impact = any(term in q for term in IMPACT_HINTS)
    wants_reg = any(term in q for term in REG_HINTS)
    wants_citations = any(term in q for term in CITATION_HINTS)
    wants_recency = any(term in q for term in RECENCY_HINTS)
    wants_historical = any(term in q for term in HISTORICAL_HINTS)
    wants_legal_priority = wants_reg or any(term in q for term in LEGAL_PRIORITY_HINTS)
    wants_sector = any(term in q for term in SECTOR_HINTS)
    wants_client_list = wants_clients and any(hint in q for hint in CLIENT_QUERY_HINTS)
    wants_client_detail = wants_clients and any(hint in q for hint in CLIENT_DETAIL_HINTS)
    client_intent = wants_client_list or wants_client_detail

    domains: List[str] = []
    primary_domain = (domain or "Tax").strip().lower()
    if wants_reg or wants_impact or not domains:
        domains.append(primary_domain)

    deduped: List[str] = []
    for entry in domains:
        if entry and entry not in deduped:
            deduped.append(entry)

    meta = {
        "wants_clients": wants_clients,
        "client_intent": client_intent,
        "wants_impact": wants_impact,
        "wants_regulatory": wants_reg,
        "wants_sector": wants_sector,
        "needs_citations": wants_citations,
        "needs_recency": wants_recency,
        "wants_historical": wants_historical,
        "legal_priority": wants_legal_priority,
        "domains": deduped,
    }
    if (domain or "").strip().lower() == "tax":
        tax_frame = build_tax_issue_frame(query)
        tax_plan = build_tax_retrieval_plan(query, frame=tax_frame)
        meta["tax_issue_frame"] = tax_frame.to_dict()
        meta["tax_retrieval_plan"] = tax_plan.to_dict()
        meta["tax_retrieval_query"] = tax_plan.expanded_query
        meta["legal_priority"] = True
        if tax_plan.recency_bias:
            meta["needs_recency"] = True
    return deduped, meta


def _determine_retrieval_policy(query: str, meta: Dict[str, Any]) -> Dict[str, Any]:
    if not settings.enable_search:
        return {"use_rag": False, "reason": "search disabled", "legal_priority": False}

    if meta.get("client_intent"):
        return {
            "use_rag": True,
            "reason": "client intent",
            "legal_priority": bool(meta.get("legal_priority")),
        }
    if meta.get("needs_citations") or meta.get("needs_recency") or meta.get("wants_regulatory"):
        return {"use_rag": True, "reason": "authority or recency", "legal_priority": True}

    query_text = (query or "").strip()
    query_words = query_text.split()
    if len(query_words) <= 3 and len(query_text) <= 20:
        return {"use_rag": False, "reason": "short query", "legal_priority": False}

    # Default to retrieval for substantive queries to improve grounding.
    return {"use_rag": True, "reason": "default retrieval", "legal_priority": False}


def _retrieve_brain_context(
    query: str,
    *,
    domain: str,
    domains: List[str],
    top_k: int,
    priority: Optional[str],
    include_client_kb: bool,
    legal_priority: bool,
    client_kb_mode: str,
    recency_bias: bool,
    request_cache: Optional[Dict[str, Dict[str, Any]]] = None,
) -> Dict[str, Any]:
    if not settings.BRAIN_RAG_CORE_ENABLED:
        return search_agent(
            query,
            domain=domain,
            domains=domains,
            top_k=top_k,
            priority=priority,
            include_client_kb=include_client_kb,
            legal_priority=legal_priority,
            client_kb_mode=client_kb_mode,
            recency_bias=recency_bias,
        )

    try:
        from app.services.rag_core import retrieve_context

        return retrieve_context(
            query,
            domain=domain,
            domains=domains,
            top_k=top_k,
            priority=priority,
            include_client_kb=include_client_kb,
            legal_priority=legal_priority,
            client_kb_mode=client_kb_mode,
            recency_bias=recency_bias,
            cache=request_cache,
        )
    except Exception as exc:  # noqa: BLE001
        logger.warning("rag_core retrieval failed; falling back to search_agent: %s", exc)
        fallback = search_agent(
            query,
            domain=domain,
            domains=domains,
            top_k=top_k,
            priority=priority,
            include_client_kb=include_client_kb,
            legal_priority=legal_priority,
            client_kb_mode=client_kb_mode,
            recency_bias=recency_bias,
        )
        if isinstance(fallback, dict):
            fallback = dict(fallback)
            fallback["rag_core_fallback"] = True
            fallback["rag_core_error"] = type(exc).__name__
        return fallback


def run_pipeline(
    query: str,
    files_context: str,
    chat_history: List[Dict[str, Any]],
    stream: bool = False,
    domain: str = "Tax",
    persona: Optional[str] = None,
    model: Optional[str] = None,
    force_client_context: bool = False,
) -> Union[str, tuple[str, Dict[str, Any]]]:
    """
    Orchestrate domain routing, KB, safety, and final LLM call.
    
    Args:
        query: User's question
        files_context: Context from uploaded files
        chat_history: Conversation history in PromptFlow format
        stream: Whether to stream the response
        domain: The domain to route to (Tax, Trade, ESG, PMO)
        persona: Optional persona for system prompt customization
        model: Optional model deployment to use (defaults to BASE_MODEL)
        
    Returns:
        If stream=False: tuple of (answer_text, search_metadata)
        If stream=True: answer_text only
    """
    prompt_for_models = query

    # Search is always enabled (connected to database)
    # Gatekeeper runs only in thinking mode
    retrieval_domains, retrieval_meta = _detect_retrieval_plan(prompt_for_models, domain)
    retrieval_query = retrieval_meta.get("tax_retrieval_query") or prompt_for_models
    retrieval_policy = _determine_retrieval_policy(prompt_for_models, retrieval_meta)
    if force_client_context:
        retrieval_policy["use_rag"] = True
        retrieval_policy["reason"] = "client context override"

    include_client_kb = bool(retrieval_meta.get("client_intent") or force_client_context)
    recency_bias = bool(retrieval_meta.get("needs_recency"))

    if retrieval_meta.get("client_intent"):
        priority = "client"
    elif settings.RAG_REGULATORY_FIRST or retrieval_meta.get("wants_regulatory"):
        priority = "regulatory"
    else:
        priority = None
    request_rag_cache: Dict[str, Dict[str, Any]] = {}

    if retrieval_policy.get("use_rag") and settings.enable_gatekeeper and settings.enable_search:
        # Thinking mode: run gatekeeper + search + local KB in parallel
        loop = asyncio.new_event_loop()
        try:
            gatekeeper_future = loop.run_in_executor(_executor, evaluate_question, prompt_for_models, None)
            search_future = loop.run_in_executor(
                _executor,
                lambda: _retrieve_brain_context(
                    retrieval_query,
                    domain=domain,
                    domains=retrieval_domains,
                    top_k=10,
                    priority=priority,
                    include_client_kb=include_client_kb,
                    legal_priority=bool(retrieval_policy.get("legal_priority")),
                    client_kb_mode="full" if force_client_context else "auto",
                    recency_bias=recency_bias,
                    request_cache=request_rag_cache,
                ),
            )
            gatekeeper_json, merged_search = loop.run_until_complete(
                asyncio.gather(gatekeeper_future, search_future)
            )
        finally:
            loop.close()
    elif retrieval_policy.get("use_rag") and settings.enable_search:
        # Instant mode: search + local KB, no gatekeeper
        gatekeeper_json = '{"verdict":"Good","questions":[]}'
        merged_search = _retrieve_brain_context(
            retrieval_query,
            domain=domain,
            domains=retrieval_domains,
            top_k=10,
            priority=priority,
            include_client_kb=include_client_kb,
            legal_priority=bool(retrieval_policy.get("legal_priority")),
            client_kb_mode="full" if force_client_context else "auto",
            recency_bias=recency_bias,
            request_cache=request_rag_cache,
        )
    else:
        # Fallback: no search, no gatekeeper (shouldn't happen with current config)
        gatekeeper_json = '{"verdict":"Good","questions":[]}'
        merged_search = {"kb_text": "", "citations": []}

    retrieval_plan = dict(retrieval_meta)
    retrieval_plan.update(retrieval_policy)
    tax_plan = retrieval_meta.get("tax_retrieval_plan") if isinstance(retrieval_meta, dict) else None
    retrieval_plan["legal_hierarchy"] = (
        tax_plan.get("source_hierarchy")
        if isinstance(tax_plan, dict) and tax_plan.get("source_hierarchy")
        else [
            "statute",
            "regulation",
            "case law",
            "guidance",
            "secondary commentary",
        ]
    )
    retrieval_plan["retrieval_query"] = retrieval_query

    context_json = build_prompt_context(merged_search, chat_history, query, retrieval_plan=retrieval_plan)

    # Get the appropriate domain handler
    handler = HANDLERS.get(domain, HANDLERS.get("Tax"))

    # Call domain handler with correct parameters
    answer = handler(
        chat_history=chat_history,
        chat_input=query,
        context_json=context_json,
        gatekeeper_verdict_raw=gatekeeper_json,
        attachments_text=files_context,
        persona=persona,
        model=model
    )
    
    # Return both answer and search metadata for non-streaming responses
    if not stream:
        return answer, merged_search
    
    return answer


async def run_pipeline_stream(
    query: str,
    files_context: str,
    chat_history: List[Dict[str, Any]],
    domain: str = "Tax",
    persona: Optional[str] = None,
    model: Optional[str] = None,
    force_client_context: bool = False,
) -> tuple[AsyncGenerator[str, None], Dict[str, Any], str, Dict[str, Any]]:
    prompt_for_models = query

    retrieval_domains, retrieval_meta = _detect_retrieval_plan(prompt_for_models, domain)
    retrieval_query = retrieval_meta.get("tax_retrieval_query") or prompt_for_models
    retrieval_policy = _determine_retrieval_policy(prompt_for_models, retrieval_meta)
    if force_client_context:
        retrieval_policy["use_rag"] = True
        retrieval_policy["reason"] = "client context override"

    include_client_kb = bool(retrieval_meta.get("client_intent") or force_client_context)
    recency_bias = bool(retrieval_meta.get("needs_recency"))

    if retrieval_meta.get("client_intent"):
        priority = "client"
    elif settings.RAG_REGULATORY_FIRST or retrieval_meta.get("wants_regulatory"):
        priority = "regulatory"
    else:
        priority = None
    request_rag_cache: Dict[str, Dict[str, Any]] = {}

    if retrieval_policy.get("use_rag") and settings.enable_search:
        if settings.enable_gatekeeper:
            gatekeeper_future = asyncio.to_thread(evaluate_question, prompt_for_models, None)
            search_future = asyncio.to_thread(
                _retrieve_brain_context,
                retrieval_query,
                domain=domain,
                domains=retrieval_domains,
                top_k=10,
                priority=priority,
                include_client_kb=include_client_kb,
                legal_priority=bool(retrieval_policy.get("legal_priority")),
                client_kb_mode="full" if force_client_context else "auto",
                recency_bias=recency_bias,
                request_cache=request_rag_cache,
            )
            gatekeeper_json, merged_search = await asyncio.gather(gatekeeper_future, search_future)
        else:
            gatekeeper_json = '{"verdict":"Good","questions":[]}'
            merged_search = await asyncio.to_thread(
                _retrieve_brain_context,
                retrieval_query,
                domain=domain,
                domains=retrieval_domains,
                top_k=10,
                priority=priority,
                include_client_kb=include_client_kb,
                legal_priority=bool(retrieval_policy.get("legal_priority")),
                client_kb_mode="full" if force_client_context else "auto",
                recency_bias=recency_bias,
                request_cache=request_rag_cache,
            )
    else:
        gatekeeper_json = '{"verdict":"Good","questions":[]}'
        merged_search = {"kb_text": "", "citations": []}

    retrieval_plan = dict(retrieval_meta)
    retrieval_plan.update(retrieval_policy)
    tax_plan = retrieval_meta.get("tax_retrieval_plan") if isinstance(retrieval_meta, dict) else None
    retrieval_plan["legal_hierarchy"] = (
        tax_plan.get("source_hierarchy")
        if isinstance(tax_plan, dict) and tax_plan.get("source_hierarchy")
        else [
            "statute",
            "regulation",
            "case law",
            "guidance",
            "secondary commentary",
        ]
    )
    retrieval_plan["retrieval_query"] = retrieval_query

    context_json = build_prompt_context(merged_search, chat_history, query, retrieval_plan=retrieval_plan)

    handler = HANDLERS_STREAM.get(domain, HANDLERS_STREAM.get("Tax"))

    async def _stream() -> AsyncGenerator[str, None]:
        async for token in handler(
            chat_history=chat_history,
            chat_input=query,
            context_json=context_json,
            gatekeeper_verdict_raw=gatekeeper_json,
            attachments_text=files_context,
            persona=persona,
            model=model,
        ):
            yield token

    return _stream(), merged_search, gatekeeper_json, retrieval_plan
