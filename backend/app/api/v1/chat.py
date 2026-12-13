import logging
from pathlib import Path
from typing import Any, Dict, List, Optional
from fastapi import APIRouter, HTTPException, UploadFile, File
from pydantic import ValidationError

from app.schemas.chat import ChatRequest, ChatResponse, ChatMessage
from app.services.chat_orchestrator import (
    resolve_domain, stringify_route_meta, run_chat_pipeline,
    compose_combined_prompt, pf_history_from_messages,
    compact_attachments_text, tidy_llm_text, MAX_CONTEXT_MESSAGES,
    normalize_sources, add_inline_citations, append_footnotes,
)
from app.router.classify import classify as run_classify  # your existing classifier
from app.utils.document_parser import parse_document

router = APIRouter()

MAX_ATTACHMENT_SIZE_BYTES = 50 * 1024 * 1024
MAX_PARSED_ATTACHMENT_CHARS = 120_000
SUPPORTED_ATTACHMENT_EXTENSIONS = {
    ".pdf",
    ".doc",
    ".docx",
    ".txt",
    ".md",
    ".rtf",
    ".csv",
    ".json",
    ".xls",
    ".xlsx",
    ".ppt",
    ".pptx",
}


@router.post("/parse-attachments")
async def parse_attachments(files: List[UploadFile] = File(...)) -> Dict[str, Any]:
    if not files:
        raise HTTPException(status_code=400, detail="No files provided.")

    parsed: List[Dict[str, Any]] = []
    errors: List[str] = []

    for upload in files:
        filename = upload.filename or "document"
        suffix = Path(filename).suffix.lower()
        if suffix not in SUPPORTED_ATTACHMENT_EXTENSIONS:
            errors.append(f"{filename}: unsupported file type ({suffix or 'no extension'}).")
            continue

        content = await upload.read()
        if not content:
            errors.append(f"{filename}: file is empty.")
            continue
        if len(content) > MAX_ATTACHMENT_SIZE_BYTES:
            errors.append(f"{filename}: exceeds 50MB limit.")
            continue

        extracted = parse_document(content, filename)
        extracted = (extracted or "").strip()
        if not extracted:
            errors.append(f"{filename}: no extractable text found.")
            continue

        if len(extracted) > MAX_PARSED_ATTACHMENT_CHARS:
            extracted = (
                f"{extracted[:MAX_PARSED_ATTACHMENT_CHARS]}\n\n"
                f"[Truncated to {MAX_PARSED_ATTACHMENT_CHARS} characters for chat context.]"
            )

        parsed.append(
            {
                "name": filename,
                "size": len(content),
                "content": f"[Document: {filename}]\n\n{extracted}",
            }
        )

    return {"attachments": parsed, "errors": errors}

@router.post("", response_model=ChatResponse)
async def chat_route(payload: ChatRequest) -> ChatResponse:
    user_text = (payload.message or "").strip()
    if not user_text:
        raise HTTPException(status_code=400, detail="Message is empty.")
    
    logger = logging.getLogger(__name__)
    logger.info(f"Chat request received - Message length: {len(user_text)}, Attachments: {len(payload.attachments or [])}")
    logger.info(f"Research flags - web_search_enabled: {payload.web_search_enabled}, deep_research_enabled: {payload.deep_research_enabled}")
    if payload.attachments:
        logger.info(f"Attachment sizes: {[len(att) for att in payload.attachments]}")

    # normalize history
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

    # PF history
    history_pf = pf_history_from_messages(history_messages)

    attachments_text = ""
    if payload.attachments:
        attachments_text = compact_attachments_text(payload.attachments)
        logger.info(f"Processed attachments into {len(attachments_text)} characters of context")

    combined_prompt = compose_combined_prompt(user_text, attachments_text)
    logger.info(f"Combined prompt length: {len(combined_prompt)}")

    route_meta = payload.route_meta if isinstance(payload.route_meta, dict) else {}
    final_domain: Optional[str] = None

    if payload.domain:
        try:
            final_domain = resolve_domain(payload.domain)
        except HTTPException:
            final_domain = None
        except Exception:
            raise HTTPException(status_code=500, detail="Unable to resolve requested domain.")

    override = (payload.override or "").strip()
    if override and override.lower() != "auto":
        final_domain = resolve_domain(override)
        route_meta = {"label": final_domain, "confidence": 1.0, "reasons": "user override", "heuristic": final_domain}
    elif final_domain is None:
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
        logger.info("No domain resolved; defaulting to Tax")
        route_meta = stringify_route_meta(route_meta, label=final_domain)
    try:
        assistant_reply, research_context, research_sources, optimized_query, clarifying_questions, kb_citations = await run_chat_pipeline(
            domain=final_domain,
            history_pf=history_pf,
            user_text=user_text,
            combined_prompt=combined_prompt,
            attachments_text=attachments_text,
            persona=payload.persona,
            web_search_enabled=payload.web_search_enabled,
            deep_research_enabled=payload.deep_research_enabled,
            history_messages=history_messages,  # Pass the raw history for follow-up detection
            model=payload.model,  # Pass selected model
            client_context_enabled=payload.client_context_enabled,
        )
        logger.info(f"Processing KB citations in chat.py: {len(kb_citations) if kb_citations else 0} citations")
        final_sources = normalize_sources(research_sources, kb_citations)
        if not final_sources:
            logger.warning("No KB citations received from pipeline")
        
    except Exception as exc:  # noqa: BLE001
        logger.error("Chat pipeline failed", exc_info=True)
        assistant_reply = (
            "Sorry, I could not complete that tax analysis right now. "
            "Please try again with a shorter prompt or check the source context. "
            "The technical detail has been logged for review."
        )
        research_context = None
        final_sources = None
        optimized_query = None
        clarifying_questions = None
    tided_text = tidy_llm_text(assistant_reply)
    tided_text = add_inline_citations(tided_text, final_sources)
    tided_text = append_footnotes(tided_text, final_sources)
    assistant_reply = tided_text
    history_messages.append({"role": "assistant", "content": assistant_reply})
    if len(history_messages) > MAX_CONTEXT_MESSAGES:
        history_messages = history_messages[-MAX_CONTEXT_MESSAGES:]

    try:
        serialized_history = [ChatMessage(**item) for item in history_messages]
    except ValidationError:
        raise HTTPException(status_code=500, detail="Failed to serialize chat history.")

    return ChatResponse(
        answer=assistant_reply,
        domain=final_domain,
        route=route_meta,
        history=serialized_history,
        combined_prompt=combined_prompt,
        attachments_text=attachments_text,
        research_context=research_context,
        research_sources=final_sources,
        optimized_query=optimized_query,
        clarifying_questions=clarifying_questions,
    )

