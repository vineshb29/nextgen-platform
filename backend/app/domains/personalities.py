from __future__ import annotations

from datetime import datetime
from zoneinfo import ZoneInfo


def compose_system_prompt(base_prompt: str, persona: str | None = None) -> str:
    """Combine the base domain prompt with an optional persona overlay."""
    system_prompt = base_prompt

    if persona:
        persona = persona.strip()
        if persona:
            system_prompt = f"{system_prompt}\n\n# Persona Override\n{persona}"

    now_local = datetime.now(ZoneInfo("Europe/Amsterdam"))
    today_local = now_local.date()
    system_prompt = (
        f"{system_prompt}\n\n# Runtime Context\n"
        f"Today's date: {today_local.isoformat()} (DD-MM-YYYY: {today_local.strftime('%d-%m-%Y')}).\n"
        f"Current local time: {now_local.strftime('%H:%M')} (Europe/Amsterdam)."
    )
    return system_prompt
