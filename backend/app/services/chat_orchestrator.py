from __future__ import annotations
import re
import asyncio
from typing import Any, AsyncGenerator, Dict, List, Optional
from fastapi import HTTPException

from app.domains._common import to_pf_chat_history, compact_text
from app.services.pipeline import run_pipeline, run_pipeline_stream

_ALLOWED_DOMAINS = {
    "tax": "Tax",
    "general": "Tax",
    "trade": "Tax",
    "customs": "Tax",
    "esg": "Tax",
    "pmo": "Tax",
}
MAX_CONTEXT_MESSAGES = 12

def resolve_domain(value: str) -> str:
    key = (value or "").strip().lower()
    if key not in _ALLOWED_DOMAINS:
        # TaxVelocity is tax-native; unknown or legacy domains resolve to Tax.
        return _ALLOWED_DOMAINS["tax"]
    return _ALLOWED_DOMAINS[key]

def seed_history_if_empty(history: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    return history or [{"inputs": {"question": "Hi"}, "outputs": {"answer": "Hello!"}}]

def stringify_route_meta(meta: Optional[Dict[str, Any]], *, label: str) -> Dict[str, Any]:
    base = meta.copy() if isinstance(meta, dict) else {}
    base["label"] = label
    base.setdefault("confidence", 0.0)
    return base

def compose_combined_prompt(user_text: str, attachments_text: str) -> str:
    if attachments_text:
        return f"ATTACHMENT_CONTEXT:\n{attachments_text}\n\nUSER_QUESTION:\n{user_text}"
    return user_text

async def run_chat_pipeline(
    *,
    domain: str,
    history_pf: List[Dict[str, Any]],
    user_text: str,
    combined_prompt: str,
    attachments_text: str,
    persona: Optional[str],
    web_search_enabled: bool = False,
    deep_research_enabled: bool = False,
    history_messages: Optional[List[Dict[str, Any]]] = None,  # Add this for better follow-up detection
    model: Optional[str] = None,  # Selected model deployment
    client_context_enabled: bool = False,
) -> tuple[str, Optional[str], Optional[List[Dict[str, str]]], Optional[str], Optional[List[str]], Optional[List[Dict[str, str]]]]:
    """
    Run the chat pipeline with optional research capabilities.
    
    Returns:
        Tuple of (assistant_reply, research_context, research_sources, optimized_query, clarifying_questions, kb_citations)
    """
    research_context = None
    research_sources = None
    optimized_query = None
    clarifying_questions = None
    kb_citations = None
    
    # Perform research if enabled
    if deep_research_enabled or web_search_enabled:
        from app.services.research import deep_research, web_search, generate_clarifying_questions
        import logging
        logger = logging.getLogger(__name__)
        
        try:
            if deep_research_enabled:
                # Check if this is a follow-up to clarifying questions
                # Look at the recent history to detect if we asked questions
                is_follow_up = False
                original_query = None
                
                if history_messages and len(history_messages) >= 2:
                    # Check the last assistant message for clarifying questions markers
                    # Look for our specific question prompt format or check metadata
                    for msg in reversed(history_messages[:-1]):  # Exclude current user message
                        if msg.get("role") == "assistant":
                            content = msg.get("content", "")
                            # Check if this message is asking for clarification
                            # We shortened the message, so check for the brief version
                            if "I'll need a bit more information" in content or "To provide better research" in content:
                                is_follow_up = True
                                # Find the original user query (message before the questions)
                                for prev_msg in reversed(history_messages[:-1]):
                                    if prev_msg.get("role") == "user":
                                        original_query = prev_msg.get("content", "")
                                        break
                                logger.info(f"🔄 Detected follow-up response to clarifying questions")
                                break
                            # Only check the most recent assistant message
                            break
                
                if not is_follow_up:
                    # First time - check if we should ask clarifying questions
                    clarification_result = await generate_clarifying_questions(user_text)
                    
                    if clarification_result.get("needs_clarification"):
                        # Return questions WITHOUT running the full pipeline
                        questions = clarification_result.get("questions", [])
                        logger.info(f"❓ Generated {len(questions)} clarifying questions - NOT performing research yet")
                        clarifying_questions = questions
                        
                        # Return a brief message - the frontend will display the questions in the yellow box
                        assistant_reply = "I'll need a bit more information to provide you with the most accurate and comprehensive research."
                        
                        return assistant_reply, research_context, research_sources, optimized_query, clarifying_questions, kb_citations
                
                # Either no clarification needed, or this is a follow-up with answers
                combined_context = user_text
                if is_follow_up and original_query:
                    combined_context = f"{original_query}\n\nRefined with: {user_text}"
                    logger.info(f"📝 Combined original query with follow-up answers: {combined_context[:100]}...")
                
                logger.info(f"🔬 Performing deep research for: {combined_context[:100]}...")
                research_result = await deep_research(combined_context, max_iterations=2, results_per_search=3)
                optimized_query = research_result.get("optimized_query", user_text)
            else:
                logger.info(f"🌐 Performing web search for: {user_text[:100]}...")
                research_result = await web_search(user_text, num_results=5)
            
            if research_result.get("success"):
                research_context = research_result.get("summary", "")
                research_sources = research_result.get("results", [])
                
                # Enhance the combined prompt with research context
                if research_context:
                    combined_prompt = f"{combined_prompt}\n\n---\n\n{research_context}"
                    logger.info(f"✅ Research context added ({len(research_context)} chars)")
            else:
                logger.warning("Research failed, continuing without research context")
        except Exception as e:
            logger.error(f"Research error: {e}")
            # Continue without research if it fails
    
    # Run the pipeline and get both answer and KB citations (off the event loop)
    result = await asyncio.to_thread(
        run_pipeline,
        query=user_text,
        files_context=attachments_text or "",
        chat_history=history_pf,
        stream=False,
        domain=domain,
        persona=persona,
        model=model,
        force_client_context=client_context_enabled,
    )
    
    # Handle both old and new return formats
    if isinstance(result, tuple) and len(result) == 2:
        assistant_reply, search_metadata = result
        # Extract KB citations from search metadata
        kb_citations = search_metadata.get("citations", [])
        
        # Debug logging
        import logging
        logger = logging.getLogger(__name__)
        logger.info(f"🔖 KB citations extracted: {len(kb_citations)} citations")
        if kb_citations:
            for i, cit in enumerate(kb_citations[:3], 1):
                logger.info(f"   {i}. {cit.get('title', 'No title')} - Index: {cit.get('index', 'N/A')}")
    else:
        assistant_reply = result
        kb_citations = None
    
    return assistant_reply, research_context, research_sources, optimized_query, clarifying_questions, kb_citations


async def run_chat_pipeline_stream(
    *,
    domain: str,
    history_pf: List[Dict[str, Any]],
    user_text: str,
    combined_prompt: str,
    attachments_text: str,
    persona: Optional[str],
    web_search_enabled: bool = False,
    deep_research_enabled: bool = False,
    history_messages: Optional[List[Dict[str, Any]]] = None,
    model: Optional[str] = None,
    client_context_enabled: bool = False,
) -> tuple[
    AsyncGenerator[str, None],
    Optional[str],
    Optional[List[Dict[str, str]]],
    Optional[str],
    Optional[List[str]],
    Optional[List[Dict[str, str]]],
    Optional[Dict[str, Any]],
]:
    research_context = None
    research_sources = None
    optimized_query = None
    clarifying_questions = None
    kb_citations = None

    if deep_research_enabled or web_search_enabled:
        from app.services.research import deep_research, web_search, generate_clarifying_questions
        import logging
        logger = logging.getLogger(__name__)

        try:
            if deep_research_enabled:
                is_follow_up = False
                original_query = None

                if history_messages and len(history_messages) >= 2:
                    for msg in reversed(history_messages[:-1]):
                        if msg.get("role") == "assistant":
                            content = msg.get("content", "")
                            if "I'll need a bit more information" in content or "To provide better research" in content:
                                is_follow_up = True
                                for prev_msg in reversed(history_messages[:-1]):
                                    if prev_msg.get("role") == "user":
                                        original_query = prev_msg.get("content", "")
                                        break
                                logger.info("?? Detected follow-up response to clarifying questions")
                                break
                            break

                if not is_follow_up:
                    clarification_result = await generate_clarifying_questions(user_text)

                    if clarification_result.get("needs_clarification"):
                        questions = clarification_result.get("questions", [])
                        logger.info("? Generated %s clarifying questions - NOT performing research yet", len(questions))
                        clarifying_questions = questions
                        assistant_reply = (
                            "I'll need a bit more information to provide you with the most accurate and comprehensive research."
                        )

                        async def _clarify_stream() -> AsyncGenerator[str, None]:
                            yield assistant_reply

                        return (
                            _clarify_stream(),
                            research_context,
                            research_sources,
                            optimized_query,
                            clarifying_questions,
                            kb_citations,
                            None,
                        )

                combined_context = user_text
                if is_follow_up and original_query:
                    combined_context = f"{original_query}\n\nRefined with: {user_text}"
                    logger.info("?? Combined original query with follow-up answers: %s...", combined_context[:100])

                logger.info("?? Performing deep research for: %s...", combined_context[:100])
                research_result = await deep_research(combined_context, max_iterations=2, results_per_search=3)
                optimized_query = research_result.get("optimized_query", user_text)
            else:
                logger.info("?? Performing web search for: %s...", user_text[:100])
                research_result = await web_search(user_text, num_results=5)

            if research_result.get("success"):
                research_context = research_result.get("summary", "")
                research_sources = research_result.get("results", [])

                if research_context:
                    combined_prompt = f"{combined_prompt}\n\n---\n\n{research_context}"
                    logger.info("? Research context added (%s chars)", len(research_context))
            else:
                logger.warning("Research failed, continuing without research context")
        except Exception as e:
            logger.error("Research error: %s", e)

    stream, merged_search, _, retrieval_plan = await run_pipeline_stream(
        query=user_text,
        files_context=attachments_text or "",
        chat_history=history_pf,
        domain=domain,
        persona=persona,
        model=model,
        force_client_context=client_context_enabled,
    )

    if isinstance(merged_search, dict):
        kb_citations = merged_search.get("citations", [])

    return (
        stream,
        research_context,
        research_sources,
        optimized_query,
        clarifying_questions,
        kb_citations,
        retrieval_plan,
    )

def tidy_llm_text(text: str) -> str:
    t = (text or "").strip().replace("\r\n", "\n")
    t = re.sub(r"^(understood[—\-:, ]+.*\n+)+", "", t, flags=re.IGNORECASE)
    t = re.sub(r"^after reviewing[^\n]*\n(\n|.)*?\n\n", "", t, flags=re.IGNORECASE)
    t = re.sub(r"\n{3,}", "\n\n", t)
    t = re.sub(r"^(\s*\d+[.)])\s*(?=\S)", r"\1 ", t, flags=re.MULTILINE)
    t = re.sub(r"^\s*[•–—*]\s+", "- ", t, flags=re.MULTILINE)
    t = "\n".join(line.rstrip() for line in t.split("\n"))
    t = re.sub(r"^>\s*(.+)$", r"\1", t, flags=re.MULTILINE)
    return t

def pf_history_from_messages(history_messages: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    return seed_history_if_empty(to_pf_chat_history(history_messages))

def compact_attachments_text(attachments: List[str]) -> str:
    if not attachments:
        return ""
    return compact_text("\n\n".join(attachments)).strip()


def _source_to_dict(source: Any) -> Dict[str, Any]:
    if hasattr(source, "model_dump"):
        return source.model_dump()
    if hasattr(source, "dict"):
        return source.dict()
    if isinstance(source, dict):
        return dict(source)
    try:
        return dict(source)
    except Exception:
        return {}


def _looks_like_url(value: str) -> bool:
    if not value:
        return False
    lower = value.strip().lower()
    return lower.startswith("http://") or lower.startswith("https://")

def _is_blob_url(value: str) -> bool:
    if not value:
        return False
    lower = value.strip().lower()
    return "blob.core.windows.net" in lower or ".blob." in lower


def normalize_sources(
    research_sources: Optional[List[Any]],
    kb_citations: Optional[List[Dict[str, Any]]],
) -> Optional[List[Dict[str, Any]]]:
    merged: List[Dict[str, Any]] = []
    seen: set[str] = set()

    for src in research_sources or []:
        data = _source_to_dict(src)
        if not data:
            continue
        title = (data.get("title") or "").strip()
        source = (data.get("source") or "").strip()
        url = (data.get("url") or "").strip()
        if not url and _looks_like_url(source):
            url = source
        if _is_blob_url(url):
            url = ""

        key = url or source or title
        if not key or key in seen:
            continue
        seen.add(key)

        cleaned = {
            "title": title or "Source",
            "url": url or None,
            "source": source or None,
            "index": data.get("index"),
            "snippet": data.get("snippet"),
        }
        cleaned = {k: v for k, v in cleaned.items() if v not in (None, "")}
        merged.append(cleaned)

    for citation in kb_citations or []:
        title = (citation.get("title") or "").strip()
        source = (citation.get("source") or "").strip()
        url = source if _looks_like_url(source) else ""
        if _is_blob_url(url):
            url = ""
        key = url or source or title
        if not key or key in seen:
            continue
        seen.add(key)
        cleaned = {
            "title": title or "Source",
            "url": url or None,
            "source": source or None,
            "index": citation.get("index"),
            "snippet": citation.get("snippet"),
            "document_id": citation.get("document_id") or citation.get("doc_id"),
            "chunk_id": citation.get("chunk_id"),
            "chunk_index": citation.get("chunk_index"),
            "source_type": citation.get("source_type") or citation.get("sourceType"),
            "sourceType": citation.get("sourceType") or citation.get("source_type"),
            "verified": citation.get("verified"),
            "is_verified": citation.get("is_verified"),
        }
        cleaned = {k: v for k, v in cleaned.items() if v not in (None, "")}
        merged.append(cleaned)

    return merged or None


def append_footnotes(answer: str, sources: Optional[List[Dict[str, Any]]]) -> str:
    if not sources:
        return answer

    refs: List[str] = []
    seen: set[str] = set()
    for source in sources:
        title = (source.get("title") or "").strip()
        ref = title or (source.get("source") or "").strip()
        if not ref:
            continue
        if _looks_like_url(ref) or _is_blob_url(ref):
            continue
        if ref in seen:
            continue
        seen.add(ref)
        refs.append(ref)

    if not refs:
        return answer

    footnotes = "\n".join(f"[{idx}] {ref}" for idx, ref in enumerate(refs, start=1))
    return f"{(answer or '').rstrip()}\n\nSources:\n{footnotes}"


def add_inline_citations(answer: str, sources: Optional[List[Dict[str, Any]]]) -> str:
    if not sources:
        return answer

    refs: List[str] = []
    seen: set[str] = set()
    for source in sources:
        title = (source.get("title") or "").strip()
        ref = title or (source.get("source") or "").strip()
        if not ref:
            continue
        if _looks_like_url(ref) or _is_blob_url(ref):
            continue
        if ref in seen:
            continue
        seen.add(ref)
        refs.append(ref)

    if not refs:
        return answer

    paragraphs = (answer or "").split("\n\n")
    if not paragraphs:
        return answer

    ref_idx = 0
    last_para_index = len(paragraphs) - 1
    for i, para in enumerate(paragraphs):
        if ref_idx >= len(refs):
            break
        stripped = para.strip()
        if not stripped or stripped.startswith("```"):
            continue
        marker = f"[{ref_idx + 1}]"
        if marker in para:
            ref_idx += 1
            continue
        paragraphs[i] = f"{para} {marker}"
        ref_idx += 1

    if ref_idx < len(refs):
        marker = " ".join(f"[{i + 1}]" for i in range(ref_idx, len(refs)))
        paragraphs[last_para_index] = f"{paragraphs[last_para_index]} {marker}"

    return "\n\n".join(paragraphs)
