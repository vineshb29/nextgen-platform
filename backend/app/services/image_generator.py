"""
AI image generation service used by PPT generator.

Priority order:
1) Azure OpenAI Images (DALL·E 3) when AZURE_OPENAI_* env vars are present
2) OpenAI Images (gpt-image-1) when OPENAI_API_KEY is present

Returns image bytes (PNG/JPEG) or None on failure.
"""
from __future__ import annotations

import logging
from typing import Optional
from io import BytesIO

from app.core import image_client

logger = logging.getLogger("app.services.image_generator")


def _sanitize_prompt(prompt: str) -> str:
    """Replace potentially sensitive terms to avoid content policy false positives."""
    replacements = {
        "filing": "submission",
        "process flow": "workflow diagram",
        "process": "workflow",
        "procedure": "workflow",
    }
    safe = prompt
    for target, replacement in replacements.items():
        safe = safe.replace(target, replacement)
    return safe


def _generate_placeholder_image(text: str) -> Optional[bytes]:
    """Create a simple placeholder image when generation is blocked."""
    try:
        from PIL import Image, ImageDraw, ImageFont  # type: ignore
    except Exception:
        return None

    img = Image.new("RGB", (1024, 1024), color=(245, 245, 245))
    draw = ImageDraw.Draw(img)
    message = "Illustration unavailable"
    try:
        font = ImageFont.truetype("arial.ttf", 36)
    except Exception:
        font = ImageFont.load_default()
    text_width, text_height = draw.textsize(message, font=font)
    position = ((1024 - text_width) // 2, (1024 - text_height) // 2)
    draw.text(position, message, fill=(80, 80, 80), font=font)

    buf = BytesIO()
    img.save(buf, format="PNG")
    buf.seek(0)
    return buf.getvalue()


def generate_image_from_prompt(
    prompt: str,
    size: str = "1024x1024",
    *,
    style: Optional[str] = None,     # 'vivid' | 'natural' (Azure DALL·E 3)
    quality: str = "hd",       # 'standard' | 'hd'
    n: int = 1,
) -> Optional[bytes]:
    """Generate an image from a text prompt.

    Attempts in order:
    - Azure OpenAI Images (DALL·E 3) using AZURE_OPENAI_* env vars
    - OpenAI Images (gpt-image-1) using OPENAI_API_KEY

    Args:
        prompt: Description of the desired image.
        size: Image size, e.g., "512x512", "1024x1024".
        style: Optional style hint for Azure DALL·E 3 ('vivid' or 'natural').
        quality: Image quality (Azure: 'standard' or 'hd').
        n: Number of images to generate (we use first result).

    Returns:
        Image bytes if successful, else None.
    """
    if not prompt or not prompt.strip():
        return None

    sanitized_prompt = _sanitize_prompt(prompt.strip())

    result = image_client.generate_image(
        prompt=sanitized_prompt,
        legacy_prompt=prompt,
        size=size,
        style=style,
        quality=quality,
        n=n,
    )
    if result.content:
        return result.content
    if result.content_policy_blocked:
        placeholder = _generate_placeholder_image(prompt)
        if placeholder:
            return placeholder

        fallback_configs = [
            config
            for config in image_client.resolve_image_provider_configs()
            if config.provider != result.provider
        ]
        fallback_result = image_client.generate_image_with_configs(
            configs=fallback_configs,
            prompt=sanitized_prompt,
            legacy_prompt=prompt,
            size=size,
            style=style,
            quality=quality,
            n=n,
        )
        return fallback_result.content
    return None

