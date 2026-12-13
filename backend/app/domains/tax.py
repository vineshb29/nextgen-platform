from __future__ import annotations

import json
from pathlib import Path
from typing import AsyncGenerator, Optional

from app.core.llm_client import chat
from app.domains._common import DEFAULT_MAX_TOKENS, assemble_user_payload, chat_text_stream, tidy_model_text
from app.domains.personalities import compose_system_prompt
from app.tax_velocity.services.tax_advisor_engine import validate_tax_advisory_answer

PROMPTS_DIR = Path(__file__).resolve().parent.parent / "prompts"
TAX_SYSTEM_PROMPT = (PROMPTS_DIR / "tax_system.jinja2").read_text(encoding="utf-8")


VALIDATION_FLAG_LABELS = {
    "missing_citations": "Key legal conclusions should be tied back to retrieved authority.",
    "missing_relevant_period": "The relevant tax year, filing period, transaction date, or as-of date is not established.",
    "missing_uncertainty_section": "The answer should separate confirmed law from uncertainty or assumptions.",
    "missing_practical_recommendation": "The practical recommendation or next step should be explicit.",
}


def _with_validation_note(answer: str, context_json: str) -> str:
    validation = validate_tax_advisory_answer(answer, context_json)
    if validation.passed:
        return answer

    flags = [
        VALIDATION_FLAG_LABELS.get(flag, flag)
        for flag in validation.flags
        if flag != "missing_citations"
    ]
    if not flags:
        return answer

    rendered = "\n".join(f"- {flag}" for flag in flags[:3])
    return (
        f"{answer.rstrip()}\n\n"
        "**Advisor validation note:**\n"
        f"{rendered}\n"
        "Please treat the answer as provisional until these points are resolved."
    )


def answer(
    *,
    chat_history: list,
    chat_input: str,
    context_json: str,
    gatekeeper_verdict_raw: str,
    attachments_text: str = "",
    persona: Optional[str] = None,
    model: Optional[str] = None,
) -> str:
    try:
        context = json.loads(context_json or "{}")
    except json.JSONDecodeError:
        context = {}

    # Check if user is requesting a tax memo generation
    user_input_lower = chat_input.lower()
    memo_keywords = [
        "generate memo",
        "create memo",
        "write memo",
        "tax memo",
        "tax memorandum",
        "memorandum",
        "draft a memo",
        "prepare a memo",
    ]
    
    if any(keyword in user_input_lower for keyword in memo_keywords):
        # User wants to generate a tax memo
        from app.services.tax_memo_generator import generate_tax_memo_from_conversation
        
        # Extract client info (simple extraction)
        client_name = "Client"
        for msg in chat_history:
            content = msg.get("content", "")
            # Look for entity names
            if "BV" in content or "GmbH" in content or "Inc" in content:
                words = content.split()
                for i, word in enumerate(words):
                    if word in ["BV", "GmbH", "Inc", "Ltd", "LLC"]:
                        if i > 0:
                            client_name = f"{words[i-1]} {word}"
                        break
                break
        
        # Determine subject
        subject = "Tax Analysis and Recommendations"
        chat_content = " ".join([msg.get("content", "") for msg in chat_history]).lower()
        if "dividend" in chat_content:
            subject = "Dividend Withholding Tax Analysis"
        elif "transfer pricing" in chat_content:
            subject = "Transfer Pricing Documentation"
        elif "vat" in chat_content:
            subject = "VAT Registration and Compliance"
        
        try:
            memo = generate_tax_memo_from_conversation(
                client_name=client_name,
                subject_line=subject,
                chat_history=chat_history,
                context_json=context_json,
                attachments_text=attachments_text,
            )
            
            return f"""I've generated a comprehensive tax memorandum based on our conversation.

**Memorandum Details:**
- Client: {client_name}
- Subject: {subject}

---

{memo}

---

*This memorandum is a draft based on our discussion. Please review all sections carefully and verify all information before use.*"""
        except Exception as e:
            return f"I encountered an error while generating the tax memorandum: {str(e)}\n\nI can still help you with your tax questions. What would you like to discuss?"

    # Standard tax domain processing
    user_payload = assemble_user_payload(
        chat_input=chat_input,
        chat_history_pf=chat_history or [],
        attachment_text=attachments_text or "",
        gatekeeper_json=gatekeeper_verdict_raw,
        context_json=json.dumps(context, ensure_ascii=False),
        include_history_in_text=False,  # Use structured history instead
    )

    system_prompt = compose_system_prompt(TAX_SYSTEM_PROMPT, persona)

    # Import chat_text instead of chat
    from app.domains._common import chat_text
    
    # Pass history as structured messages to LLM
    response = chat_text(
        system=system_prompt,
        user=user_payload,
        temperature=0.7,
        max_tokens=DEFAULT_MAX_TOKENS,
        history_pf=chat_history or [],
        model=model,
    )

    return _with_validation_note(tidy_model_text(response), context_json)


async def answer_stream(
    *,
    chat_history: list,
    chat_input: str,
    context_json: str,
    gatekeeper_verdict_raw: str,
    attachments_text: str = "",
    persona: Optional[str] = None,
    model: Optional[str] = None,
) -> AsyncGenerator[str, None]:
    try:
        context = json.loads(context_json or "{}")
    except json.JSONDecodeError:
        context = {}

    user_input_lower = chat_input.lower()
    memo_keywords = [
        "generate memo",
        "create memo",
        "write memo",
        "tax memo",
        "tax memorandum",
        "memorandum",
        "draft a memo",
        "prepare a memo",
    ]

    if any(keyword in user_input_lower for keyword in memo_keywords):
        from app.services.tax_memo_generator import generate_tax_memo_from_conversation

        client_name = "Client"
        for msg in chat_history:
            content = msg.get("content", "")
            if "BV" in content or "GmbH" in content or "Inc" in content:
                words = content.split()
                for i, word in enumerate(words):
                    if word in ["BV", "GmbH", "Inc", "Ltd", "LLC"]:
                        if i > 0:
                            client_name = f"{words[i-1]} {word}"
                        break
                break

        subject = "Tax Analysis and Recommendations"
        chat_content = " ".join([msg.get("content", "") for msg in chat_history]).lower()
        if "dividend" in chat_content:
            subject = "Dividend Withholding Tax Analysis"
        elif "transfer pricing" in chat_content:
            subject = "Transfer Pricing Documentation"
        elif "vat" in chat_content:
            subject = "VAT Registration and Compliance"

        try:
            memo = generate_tax_memo_from_conversation(
                client_name=client_name,
                subject_line=subject,
                chat_history=chat_history,
                context_json=context_json,
                attachments_text=attachments_text,
            )

            full_text = (
                "I've generated a comprehensive tax memorandum based on our conversation.\n\n"
                f"**Memorandum Details:**\n- Client: {client_name}\n- Subject: {subject}\n\n"
                "---\n\n"
                f"{memo}\n\n"
                "---\n\n"
                "*This memorandum is a draft based on our discussion. Please review all sections carefully and verify "
                "all information before use.*"
            )
            yield full_text
            return
        except Exception as e:
            yield (
                "I encountered an error while generating the tax memorandum: "
                f"{str(e)}\n\nI can still help you with your tax questions. What would you like to discuss?"
            )
            return

    user_payload = assemble_user_payload(
        chat_input=chat_input,
        chat_history_pf=chat_history or [],
        attachment_text=attachments_text or "",
        gatekeeper_json=gatekeeper_verdict_raw,
        context_json=json.dumps(context, ensure_ascii=False),
        include_history_in_text=False,
    )

    system_prompt = compose_system_prompt(TAX_SYSTEM_PROMPT, persona)

    chunks: list[str] = []
    async for token in chat_text_stream(
        system=system_prompt,
        user=user_payload,
        temperature=0.7,
        max_tokens=DEFAULT_MAX_TOKENS,
        history_pf=chat_history or [],
        model=model,
    ):
        chunks.append(token)
        yield token

    validation_note = _with_validation_note("".join(chunks), context_json)
    original = "".join(chunks).rstrip()
    if validation_note.rstrip() != original:
        yield validation_note[len(original):]
