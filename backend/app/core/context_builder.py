# app/core/context_builder.py
from __future__ import annotations

import json
import re
from typing import Any, Dict, List

_NUM_BULLET = re.compile(r"^\s*(?:\d+[\.)]|[-*-])\s+")


def _to_str(value: object) -> str:
    try:
        return str(value)
    except Exception:
        return ""


def _normalize_streamlit_history(history: List[Dict[str, Any]] | None) -> List[Dict[str, str]]:
    if not isinstance(history, list):
        return []

    out: List[Dict[str, str]] = []
    for item in history:
        if not isinstance(item, dict):
            continue

        inputs = item.get("inputs") or {}
        outputs = item.get("outputs") or {}

        user_text = _to_str(inputs.get("question") or inputs.get("chat_input") or "")
        assistant_text = _to_str(outputs.get("answer") or outputs.get("output") or "")

        if user_text:
            out.append({"role": "user", "content": user_text})
        if assistant_text:
            out.append({"role": "assistant", "content": assistant_text})

    return out


def _split_lines(text: str | None) -> List[str]:
    if not text:
        return []
    return [line.strip() for line in text.splitlines() if line.strip()]


def _strip_bullet(text: str | None) -> str:
    return _NUM_BULLET.sub("", text or "").strip()


def _is_short(text: str | None) -> bool:
    text = (text or "").strip()
    return 0 < len(text.split()) <= 20 and len(text) <= 160


def _extract_five_questions(message: str) -> List[str]:
    lines = _split_lines(message)
    if len(lines) < 5:
        return []

    first_five = lines[:5]
    cleaned: List[str] = []
    question_marks = 0

    for line in first_five:
        if not _NUM_BULLET.match(line):
            return []
        simplified = _strip_bullet(line)
        if not _is_short(simplified):
            return []
        cleaned.append(simplified)
        if simplified.endswith("?"):
            question_marks += 1

    return cleaned if question_marks >= 3 else []


def _find_last_questions(history: List[Dict[str, str]]) -> List[str]:
    for message in reversed(history):
        if message.get("role") != "assistant":
            continue

        text = (message.get("content") or "").strip()

        explicit = re.search(r"(?is)need from you:\s*(.+)", text)
        if explicit:
            block = explicit.group(1).split("\n\n")[0]
            candidates = [
                _strip_bullet(line)
                for line in _split_lines(block)
                if _is_short(_strip_bullet(line))
            ]
            if 3 <= len(candidates) <= 7:
                return candidates[:5]

        five = _extract_five_questions(text)
        if five:
            return five[:5]

        candidates = [
            _strip_bullet(line)
            for line in _split_lines(text)
            if _is_short(_strip_bullet(line))
        ]
        if 3 <= len(candidates) <= 7 and sum(1 for line in candidates if line.endswith("?")) >= 3:
            return candidates[:5]

    return []


def _count_question_rounds(history: List[Dict[str, str]]) -> int:
    count = 0
    for message in history:
        if message.get("role") != "assistant":
            continue
        if _extract_five_questions(message.get("content") or ""):
            count += 1
    return count


def _extract_clarifications(chat_input: str | None) -> List[str]:
    clarifications: List[str] = []

    if not isinstance(chat_input, str) or not chat_input.strip():
        return clarifications

    matches = re.findall(r"^\s*(\d+)[\.)]\s*(.+?)\s*$", chat_input, flags=re.MULTILINE)
    if matches:
        ordered: dict[int, str] = {}
        for index, value in matches:
            try:
                idx = int(index)
            except Exception:
                continue
            if 1 <= idx <= 5 and _is_short(value):
                ordered[idx] = value.strip()
        if ordered:
            for idx in range(1, 6):
                if idx in ordered:
                    clarifications.append(ordered[idx])

    if not clarifications:
        lines = [line for line in _split_lines(chat_input) if _is_short(line)]
        clarifications = lines[:5]

    return clarifications


def build_prompt_context(
    search_result: Dict[str, Any] | None,
    chat_history: List[Dict[str, Any]] | None,
    chat_input: str | None,
    retrieval_plan: Dict[str, Any] | None = None,
) -> str:
    history_messages = _normalize_streamlit_history(chat_history)
    last_questions = _find_last_questions(history_messages)
    question_rounds = _count_question_rounds(history_messages)
    clarifications = _extract_clarifications(chat_input)

    search_result = search_result or {}
    kb_text = (search_result.get("packed_context") or search_result.get("kb_text") or "")[:12000]
    citations = (search_result or {}).get("citations") or []

    payload = {
        "kb_text": kb_text,
        "citations": citations[:12],
        "last_questions": last_questions,
        "clarifications": clarifications[:5],
        "question_rounds": question_rounds,
        "retrieval_plan": retrieval_plan or {},
    }

    return json.dumps(payload, ensure_ascii=False)
