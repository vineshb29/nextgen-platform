from __future__ import annotations

import json
from pathlib import Path
from typing import AsyncGenerator, Dict, List

from app.domains._common import DEFAULT_MAX_TOKENS, assemble_user_payload, chat_text, chat_text_stream, compact_text
from app.domains.personalities import compose_system_prompt

PROMPTS_DIR = Path(__file__).resolve().parent.parent / "prompts"
GENERAL_SYSTEM_PROMPT = (PROMPTS_DIR / "general_system.jinja2").read_text(encoding="utf-8")


def answer(
    *,
    chat_history: List[Dict],
    chat_input: str,
    context_json: str,
    gatekeeper_verdict_raw: str,
    attachments_text: str = "",
    persona: str | None = None,
    model: str | None = None,
) -> str:
    try:
        context = json.loads(context_json or "{}")
    except json.JSONDecodeError:
        context = {}

    if isinstance(context.get("kb_text"), str):
        context["kb_text"] = compact_text(context["kb_text"], limit=8000)

    safe_context_json = json.dumps(context, ensure_ascii=False)

    # Build user payload WITHOUT history (history will be passed as structured messages)
    user_payload = assemble_user_payload(
        chat_input=chat_input,
        chat_history_pf=chat_history,
        attachment_text=attachments_text,
        gatekeeper_json=gatekeeper_verdict_raw,
        context_json=safe_context_json,
        include_history_in_text=False,  # Use structured history instead
    )

    system_prompt = compose_system_prompt(GENERAL_SYSTEM_PROMPT, persona)

    # Pass history as structured messages to LLM
    return chat_text(
        system=system_prompt,
        user=user_payload,
        temperature=0.5,
        max_tokens=DEFAULT_MAX_TOKENS,
        history_pf=chat_history,
        model=model,
    )


async def answer_stream(
    *,
    chat_history: List[Dict],
    chat_input: str,
    context_json: str,
    gatekeeper_verdict_raw: str,
    attachments_text: str = "",
    persona: str | None = None,
    model: str | None = None,
) -> AsyncGenerator[str, None]:
    try:
        context = json.loads(context_json or "{}")
    except json.JSONDecodeError:
        context = {}

    if isinstance(context.get("kb_text"), str):
        context["kb_text"] = compact_text(context["kb_text"], limit=8000)

    safe_context_json = json.dumps(context, ensure_ascii=False)

    user_payload = assemble_user_payload(
        chat_input=chat_input,
        chat_history_pf=chat_history,
        attachment_text=attachments_text,
        gatekeeper_json=gatekeeper_verdict_raw,
        context_json=safe_context_json,
        include_history_in_text=False,
    )

    system_prompt = compose_system_prompt(GENERAL_SYSTEM_PROMPT, persona)

    async for token in chat_text_stream(
        system=system_prompt,
        user=user_payload,
        temperature=0.5,
        max_tokens=DEFAULT_MAX_TOKENS,
        history_pf=chat_history,
        model=model,
    ):
        yield token
