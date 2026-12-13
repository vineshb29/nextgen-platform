from __future__ import annotations

import json
import os
import re
from typing import Any, AsyncGenerator, Dict, List, Optional

from app.core.llm_client import async_chat_stream as _chat_stream
from app.core.llm_client import chat as _chat

# Increased from 8000 to 100000 (100KB of text per document) to support larger documents
# Note: Total context window for GPT-4/5 is ~128K tokens (~500KB text), so 100KB per doc allows multiple documents
MAX_ATTACH_CHARS = int(os.getenv("MAX_ATTACH_CHARS", "100000"))
MAX_HISTORY_PAIRS = int(os.getenv("MAX_HISTORY_PAIRS", "15"))  # Increased from 6 to 15 for better context retention
DEFAULT_TEMP = float(os.getenv("DEFAULT_ANSWER_TEMPERATURE", "0.7"))
DEFAULT_MAX_TOKENS = int(os.getenv("DEFAULT_ANSWER_MAX_TOKENS", "12000"))

_WHITESPACE_RE = re.compile(r"[ \t]+")
_MANY_NEWLINES_RE = re.compile(r"\n{3,}")
_PREAMBLE_RE = re.compile(r"^(?:understood|after reviewing)[^\n]*\n+", re.IGNORECASE)


def compact_text(value: str, limit: int = MAX_ATTACH_CHARS) -> str:
    if not value:
        return ""

    cleaned = _WHITESPACE_RE.sub(" ", value).replace("\r\n", "\n")
    cleaned = _MANY_NEWLINES_RE.sub("\n\n", cleaned).strip()

    if limit and len(cleaned) > limit:
        cleaned = cleaned[:limit] + "\n...[truncated]"
    return cleaned


def tidy_model_text(value: str) -> str:
    if not value:
        return ""

    text = value.replace("\r\n", "\n")
    text = _PREAMBLE_RE.sub("", text)
    text = _MANY_NEWLINES_RE.sub("\n\n", text)
    text = "\n".join(line.rstrip() for line in text.split("\n"))
    return text.strip()


def to_pf_chat_history(
    streamlit_messages: List[Dict[str, str]] | None,
    max_pairs: int = MAX_HISTORY_PAIRS,
) -> List[Dict[str, Dict[str, str]]]:
    pairs: List[Dict[str, Dict[str, str]]] = []
    pending_user: Optional[str] = None

    if not isinstance(streamlit_messages, list):
        return pairs

    for entry in streamlit_messages:
        role = (entry.get("role") or "").strip().lower()
        content = (entry.get("content") or "").strip()

        if not content:
            continue

        if role == "user":
            pending_user = content
        elif role == "assistant" and pending_user is not None:
            pairs.append({"inputs": {"question": pending_user}, "outputs": {"answer": content}})
            pending_user = None

    # Log if history is being truncated
    if len(pairs) > max_pairs:
        print(f"⚠️  Chat history truncated: {len(pairs)} pairs → {max_pairs} pairs (oldest messages dropped)")
    
    return pairs[-max_pairs:] if pairs else []


def pf_pairs_to_transcript(pairs: List[Dict[str, Dict[str, str]]] | None) -> str:
    lines: List[str] = []

    for item in pairs or []:
        user_value = ((item.get("inputs") or {}).get("question") or "").strip()
        assistant_value = ((item.get("outputs") or {}).get("answer") or "").strip()

        if user_value:
            lines.append("user:\n" + user_value)
        if assistant_value:
            lines.append("assistant:\n" + assistant_value)

    return "\n\n".join(lines)


def pf_pairs_to_messages(pairs: List[Dict[str, Dict[str, str]]] | None) -> List[Dict[str, str]]:
    """
    Convert PromptFlow chat history pairs to a simple message list format.
    
    Args:
        pairs: List of dicts with "inputs" and "outputs" keys
    
    Returns:
        List of message dicts with "role" and "content" keys
    """
    messages: List[Dict[str, str]] = []

    for item in pairs or []:
        user_value = ((item.get("inputs") or {}).get("question") or "").strip()
        assistant_value = ((item.get("outputs") or {}).get("answer") or "").strip()

        if user_value:
            messages.append({"role": "user", "content": user_value})
        if assistant_value:
            messages.append({"role": "assistant", "content": assistant_value})

    return messages


def assemble_user_payload(
    *,
    chat_input: str = "",
    chat_history_pf: List[Dict[str, Dict[str, str]]] | None = None,
    attachment_text: str = "",
    gatekeeper_json: str = "",
    context_json: str = "",
    include_history_in_text: bool = False
) -> str:
    """
    Combine query, gatekeeper, KB, files, and optionally chat history into a single user message.
    
    Args:
        chat_input: The user's current question
        chat_history_pf: Previous conversation turns (PromptFlow format)
        attachment_text: Uploaded file context
        gatekeeper_json: Safety/compliance context (JSON string)
        context_json: Knowledge base search results (JSON string)
        include_history_in_text: If True, embed history as text transcript
    """
    import logging
    logger = logging.getLogger(__name__)
    
    parts = []
    
    # Only include history as text if explicitly requested (legacy mode)
    if include_history_in_text and chat_history_pf:
        transcript = pf_pairs_to_transcript(chat_history_pf)
        if transcript.strip():
            parts.append(f"CONVERSATION HISTORY:\n{transcript}\n")
    
    if gatekeeper_json and gatekeeper_json != '{"verdict":"Good","questions":[]}':
        parts.append(f"COMPLIANCE CONTEXT:\n{gatekeeper_json}\n")
    if context_json and context_json != "{}":
        parts.append(f"KNOWLEDGE BASE:\n{context_json}\n")
        logger.info(f"📚 Added KNOWLEDGE BASE section with {len(context_json)} chars")
        # Log the KB content structure for debugging
        try:
            import json as json_lib
            kb_data = json_lib.loads(context_json)
            logger.info(f"   KB has {len(kb_data.get('kb_text', ''))} chars of text, {len(kb_data.get('citations', []))} citations")
        except:
            pass
    if attachment_text:
        parts.append(f"FILES CONTEXT:\n{attachment_text}\n")
        logger.info(f"📎 Added FILES CONTEXT section with {len(attachment_text)} chars: {attachment_text[:100]}...")
    else:
        logger.warning("⚠️ No attachment_text provided to assemble_user_payload")
    
    parts.append(f"CURRENT QUESTION:\n{chat_input}")
    
    final_payload = "\n".join(parts)
    logger.info(f"📦 Final user payload length: {len(final_payload)} chars, contains FILES CONTEXT: {('FILES CONTEXT:' in final_payload)}")
    
    return final_payload


def chat_text(
    system: str,
    user: str,
    *,
    temperature: float = DEFAULT_TEMP,
    max_tokens: int = DEFAULT_MAX_TOKENS,
    history_pf: Optional[List[Dict[str, Dict[str, str]]]] = None,
    model: Optional[str] = None,
) -> str:
    """
    Call LLM chat with optional conversation history.
    
    Args:
        system: System prompt
        user: User message
        temperature: Sampling temperature
        max_tokens: Maximum tokens
        history_pf: Optional PromptFlow-format history pairs
        model: Optional model deployment to use
    
    Returns:
        The LLM response text
    """
    # Convert PF history to message format if provided
    history_messages = pf_pairs_to_messages(history_pf) if history_pf else None
    
    return _chat(
        system=system,
        user=user,
        temperature=temperature,
        max_tokens=max_tokens,
        json_mode=False,
        model=model,
        history=history_messages,
    )


async def chat_text_stream(
    system: str,
    user: str,
    *,
    temperature: float = DEFAULT_TEMP,
    max_tokens: int = DEFAULT_MAX_TOKENS,
    history_pf: Optional[List[Dict[str, Dict[str, str]]]] = None,
    model: Optional[str] = None,
) -> AsyncGenerator[str, None]:
    """
    Stream LLM chat with optional conversation history.
    """
    history_messages = pf_pairs_to_messages(history_pf) if history_pf else None
    async for token in _chat_stream(
        system=system,
        user=user,
        temperature=temperature,
        max_tokens=max_tokens,
        json_mode=False,
        model=model,
        history=history_messages,
    ):
        yield token


def chat_json(
    system: str,
    user: str,
    *,
    temperature: float = 0.0,
    max_tokens: int = 256,
    safe_fallback: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    try:
        content = _chat(
            system=system,
            user=user,
            temperature=temperature,
            max_tokens=max_tokens,
            json_mode=True,
        )
        return json.loads(content or "{}")
    except Exception:
        return dict(safe_fallback or {})


def safe_json_dumps(obj: Any, limit: int = 32_000) -> str:
    try:
        payload = json.dumps(obj, ensure_ascii=False)
    except Exception:
        payload = "{}"

    if len(payload) > limit:
        payload = payload[:limit] + "...[truncated]"
    return payload


def ensure_str(value: Any) -> str:
    try:
        return str(value)
    except Exception:
        return ""
