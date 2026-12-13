from __future__ import annotations

import base64
import logging
import os
import time
from dataclasses import dataclass
from typing import Any, Optional

from app.core.config import settings

logger = logging.getLogger(__name__)

_DEFAULT_AZURE_IMAGE_DEPLOYMENT = "dall-e-3"
_DEFAULT_OPENAI_IMAGE_MODEL = "gpt-image-1"


@dataclass(frozen=True)
class ImageProviderConfig:
    provider: str
    model: str
    api_key: str
    endpoint: Optional[str] = None
    api_version: Optional[str] = None


@dataclass(frozen=True)
class ImageGenerationResult:
    content: Optional[bytes]
    provider: Optional[str] = None
    model: Optional[str] = None
    content_policy_blocked: bool = False


def _resolve_azure_config() -> Optional[ImageProviderConfig]:
    endpoint = getattr(settings, "azure_openai_base_endpoint", "") or ""
    api_key = getattr(settings, "AZURE_OPENAI_API_KEY", "") or ""
    if not endpoint or not api_key:
        return None
    return ImageProviderConfig(
        provider="azure",
        model=(getattr(settings, "AZURE_OPENAI_IMAGE_DEPLOYMENT", None) or _DEFAULT_AZURE_IMAGE_DEPLOYMENT),
        api_key=api_key,
        endpoint=str(endpoint),
        api_version=getattr(settings, "AZURE_OPENAI_API_VERSION", "2024-12-01-preview"),
    )


def _resolve_openai_config() -> Optional[ImageProviderConfig]:
    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key:
        return None
    return ImageProviderConfig(
        provider="openai",
        model=os.getenv("OPENAI_IMAGE_MODEL", _DEFAULT_OPENAI_IMAGE_MODEL),
        api_key=api_key,
    )


def resolve_image_provider_configs() -> list[ImageProviderConfig]:
    """Return configured image providers in the legacy fallback order."""
    configs: list[ImageProviderConfig] = []
    azure_config = _resolve_azure_config()
    if azure_config:
        configs.append(azure_config)
    openai_config = _resolve_openai_config()
    if openai_config:
        configs.append(openai_config)
    return configs


def _log_image_generation(
    *,
    provider: str,
    model: str,
    size: str,
    started: float,
    success: bool,
    error: BaseException | None = None,
) -> None:
    payload: dict[str, Any] = {
        "operation": "image_generation",
        "provider": provider,
        "model": model,
        "size": size,
        "success": success,
        "latency_ms": round((time.perf_counter() - started) * 1000, 1),
    }
    if error:
        payload["error_class"] = type(error).__name__
    logger.info("image_client_call %s", payload)


def _decode_image_response(resp: Any) -> Optional[bytes]:
    data = getattr(resp, "data", None)
    if not data:
        return None
    first = data[0]
    b64 = getattr(first, "b64_json", None) or getattr(first, "b64", None)
    if b64:
        return base64.b64decode(b64)

    url = getattr(first, "url", None)
    if not url:
        return None

    import httpx

    with httpx.Client(follow_redirects=True, timeout=30.0) as client_http:
        response = client_http.get(url)
        response.raise_for_status()
        return response.content


def _is_content_policy_violation(exc: BaseException) -> bool:
    message = str(exc).lower()
    return "content_policy_violation" in message or "responsibleaipolicyviolation" in message


def _generate_with_azure(
    config: ImageProviderConfig,
    *,
    prompt: str,
    size: str,
    style: Optional[str],
    quality: str,
    n: int,
) -> ImageGenerationResult:
    from openai import AzureOpenAI  # type: ignore

    started = time.perf_counter()
    try:
        client = AzureOpenAI(
            api_key=config.api_key,
            azure_endpoint=config.endpoint,
            api_version=config.api_version,
        )
        resp = client.images.generate(
            model=config.model,
            prompt=prompt,
            size=size,
            quality=quality,
            n=n,
            style=style,
        )
        content = _decode_image_response(resp)
        _log_image_generation(
            provider=config.provider,
            model=config.model,
            size=size,
            started=started,
            success=content is not None,
        )
        return ImageGenerationResult(content=content, provider=config.provider, model=config.model)
    except Exception as exc:
        _log_image_generation(
            provider=config.provider,
            model=config.model,
            size=size,
            started=started,
            success=False,
            error=exc,
        )
        return ImageGenerationResult(
            content=None,
            provider=config.provider,
            model=config.model,
            content_policy_blocked=_is_content_policy_violation(exc),
        )


def _generate_with_openai(
    config: ImageProviderConfig,
    *,
    prompt: str,
    legacy_prompt: str,
    size: str,
    quality: str,
) -> ImageGenerationResult:
    started = time.perf_counter()
    try:
        from openai import OpenAI  # type: ignore

        client = OpenAI(api_key=config.api_key)
        resp = client.images.generate(
            model=config.model,
            prompt=prompt,
            size=size,
            quality=quality,
        )
        content = _decode_image_response(resp)
        _log_image_generation(
            provider=config.provider,
            model=config.model,
            size=size,
            started=started,
            success=content is not None,
        )
        if content:
            return ImageGenerationResult(content=content, provider=config.provider, model=config.model)
    except Exception as exc:
        _log_image_generation(
            provider=config.provider,
            model=config.model,
            size=size,
            started=started,
            success=False,
            error=exc,
        )

    legacy_started = time.perf_counter()
    try:
        import openai  # type: ignore

        openai.api_key = config.api_key
        img = openai.Image.create(prompt=legacy_prompt, size=size)
        b64 = img["data"][0]["b64_json"]
        content = base64.b64decode(b64)
        _log_image_generation(
            provider="openai_legacy",
            model="Image.create",
            size=size,
            started=legacy_started,
            success=True,
        )
        return ImageGenerationResult(content=content, provider="openai_legacy", model="Image.create")
    except Exception as exc:
        _log_image_generation(
            provider="openai_legacy",
            model="Image.create",
            size=size,
            started=legacy_started,
            success=False,
            error=exc,
        )
        return ImageGenerationResult(content=None, provider=config.provider, model=config.model)


def generate_image(
    *,
    prompt: str,
    legacy_prompt: Optional[str] = None,
    size: str = "1024x1024",
    style: Optional[str] = None,
    quality: str = "hd",
    n: int = 1,
) -> ImageGenerationResult:
    """Generate image bytes through configured image providers in fallback order."""
    return generate_image_with_configs(
        configs=resolve_image_provider_configs(),
        prompt=prompt,
        legacy_prompt=legacy_prompt,
        size=size,
        style=style,
        quality=quality,
        n=n,
    )


def generate_image_with_configs(
    *,
    configs: list[ImageProviderConfig],
    prompt: str,
    legacy_prompt: Optional[str] = None,
    size: str = "1024x1024",
    style: Optional[str] = None,
    quality: str = "hd",
    n: int = 1,
) -> ImageGenerationResult:
    """Generate image bytes through an explicit provider list."""
    for config in configs:
        if config.provider == "azure":
            result = _generate_with_azure(
                config,
                prompt=prompt,
                size=size,
                style=style,
                quality=quality,
                n=n,
            )
        else:
            result = _generate_with_openai(
                config,
                prompt=prompt,
                legacy_prompt=legacy_prompt or prompt,
                size=size,
                quality=quality,
            )

        if result.content or result.content_policy_blocked:
            return result

    return ImageGenerationResult(content=None)
