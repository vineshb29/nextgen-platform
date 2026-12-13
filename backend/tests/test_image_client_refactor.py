from __future__ import annotations

import base64
import logging
from types import SimpleNamespace

from app.core import image_client
from app.services import image_generator


def _image_response(content: bytes):
    return SimpleNamespace(data=[SimpleNamespace(b64_json=base64.b64encode(content).decode("ascii"))])


def test_image_generator_delegates_to_image_client(monkeypatch):
    calls = []

    def fake_generate_image(**kwargs):
        calls.append(kwargs)
        return image_client.ImageGenerationResult(content=b"image-bytes", provider="azure", model="dall-e-3")

    monkeypatch.setattr(image_generator.image_client, "generate_image", fake_generate_image)

    result = image_generator.generate_image_from_prompt(
        "process flow for tax filing",
        size="1024x1024",
        style="natural",
        quality="standard",
        n=1,
    )

    assert result == b"image-bytes"
    assert calls[0]["prompt"] == "workflow diagram for tax submission"
    assert calls[0]["legacy_prompt"] == "process flow for tax filing"
    assert calls[0]["size"] == "1024x1024"
    assert calls[0]["style"] == "natural"
    assert calls[0]["quality"] == "standard"


def test_azure_image_generation_uses_configured_azure_client(monkeypatch):
    created = []
    image_calls = []

    monkeypatch.setattr(image_client.settings, "AZURE_OPENAI_API_KEY", "azure-key")
    monkeypatch.setattr(image_client.settings, "AZURE_OPENAI_API_VERSION", "2024-12-01-preview")
    monkeypatch.setattr(image_client.settings, "AZURE_OPENAI_IMAGE_DEPLOYMENT", "image-deployment")
    monkeypatch.setattr(image_client.settings, "AZURE_OPENAI_ENDPOINT", "https://example.openai.azure.com")
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)

    class FakeAzureOpenAI:
        def __init__(self, **kwargs):
            created.append(kwargs)
            self.images = SimpleNamespace(generate=self.generate)

        def generate(self, **kwargs):
            image_calls.append(kwargs)
            return _image_response(b"azure-image")

    monkeypatch.setattr("openai.AzureOpenAI", FakeAzureOpenAI)

    result = image_client.generate_image(prompt="safe prompt", size="1024x1024", style="vivid", quality="hd", n=1)

    assert result.content == b"azure-image"
    assert result.provider == "azure"
    assert created == [
        {
            "api_key": "azure-key",
            "azure_endpoint": "https://example.openai.azure.com",
            "api_version": "2024-12-01-preview",
        }
    ]
    assert image_calls[0] == {
        "model": "image-deployment",
        "prompt": "safe prompt",
        "size": "1024x1024",
        "quality": "hd",
        "n": 1,
        "style": "vivid",
    }


def test_openai_fallback_uses_configured_openai_client(monkeypatch):
    created = []
    image_calls = []

    monkeypatch.setattr(image_client.settings, "AZURE_OPENAI_API_KEY", "")
    monkeypatch.setenv("OPENAI_API_KEY", "openai-key")

    class FakeOpenAI:
        def __init__(self, **kwargs):
            created.append(kwargs)
            self.images = SimpleNamespace(generate=self.generate)

        def generate(self, **kwargs):
            image_calls.append(kwargs)
            return _image_response(b"openai-image")

    monkeypatch.setattr("openai.OpenAI", FakeOpenAI)

    result = image_client.generate_image(prompt="safe prompt", legacy_prompt="original prompt", size="1024x1024")

    assert result.content == b"openai-image"
    assert result.provider == "openai"
    assert created == [{"api_key": "openai-key"}]
    assert image_calls[0] == {
        "model": "gpt-image-1",
        "prompt": "safe prompt",
        "size": "1024x1024",
        "quality": "hd",
    }


def test_missing_configuration_falls_back_safely(monkeypatch):
    monkeypatch.setattr(image_client.settings, "AZURE_OPENAI_API_KEY", "")
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)

    result = image_generator.generate_image_from_prompt("safe prompt")

    assert result is None


def test_azure_exception_falls_back_to_openai_without_live_calls(monkeypatch):
    calls = []
    configs = [
        image_client.ImageProviderConfig(
            provider="azure",
            model="dall-e-3",
            api_key="azure-key",
            endpoint="https://example.openai.azure.com",
            api_version="2024-12-01-preview",
        ),
        image_client.ImageProviderConfig(provider="openai", model="gpt-image-1", api_key="openai-key"),
    ]
    monkeypatch.setattr(image_client, "resolve_image_provider_configs", lambda: configs)

    class FakeAzureOpenAI:
        def __init__(self, **kwargs):
            self.images = SimpleNamespace(generate=self.generate)

        def generate(self, **kwargs):
            calls.append(("azure", kwargs))
            raise RuntimeError("temporary Azure image failure")

    class FakeOpenAI:
        def __init__(self, **kwargs):
            self.images = SimpleNamespace(generate=self.generate)

        def generate(self, **kwargs):
            calls.append(("openai", kwargs))
            return _image_response(b"fallback-image")

    monkeypatch.setattr("openai.AzureOpenAI", FakeAzureOpenAI)
    monkeypatch.setattr("openai.OpenAI", FakeOpenAI)

    result = image_generator.generate_image_from_prompt("safe prompt")

    assert result == b"fallback-image"
    assert [provider for provider, _ in calls] == ["azure", "openai"]


def test_content_policy_exception_preserves_placeholder_behavior(monkeypatch):
    configs = [
        image_client.ImageProviderConfig(
            provider="azure",
            model="dall-e-3",
            api_key="azure-key",
            endpoint="https://example.openai.azure.com",
            api_version="2024-12-01-preview",
        )
    ]
    monkeypatch.setattr(image_client, "resolve_image_provider_configs", lambda: configs)
    monkeypatch.setattr(image_generator, "_generate_placeholder_image", lambda prompt: b"placeholder")

    class FakeAzureOpenAI:
        def __init__(self, **kwargs):
            self.images = SimpleNamespace(generate=self.generate)

        def generate(self, **kwargs):
            raise RuntimeError("content_policy_violation")

    monkeypatch.setattr("openai.AzureOpenAI", FakeAzureOpenAI)

    result = image_generator.generate_image_from_prompt("blocked prompt")

    assert result == b"placeholder"


def test_image_logging_excludes_prompt_secret_and_url(monkeypatch, caplog):
    secret_prompt = "secret-client prompt"
    caplog.set_level(logging.INFO, logger=image_client.__name__)
    monkeypatch.setattr(image_client.settings, "AZURE_OPENAI_API_KEY", "super-secret-key")
    monkeypatch.setattr(image_client.settings, "AZURE_OPENAI_IMAGE_DEPLOYMENT", "image-deployment")
    monkeypatch.setattr(image_client.settings, "AZURE_OPENAI_ENDPOINT", "https://example.openai.azure.com")
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)

    class FakeAzureOpenAI:
        def __init__(self, **kwargs):
            self.images = SimpleNamespace(generate=self.generate)

        def generate(self, **kwargs):
            return _image_response(b"image")

    monkeypatch.setattr("openai.AzureOpenAI", FakeAzureOpenAI)

    result = image_client.generate_image(prompt=secret_prompt)

    assert result.content == b"image"
    logs = "\n".join(record.getMessage() for record in caplog.records)
    assert "image_generation" in logs
    assert "azure" in logs
    assert "image-deployment" in logs
    assert secret_prompt not in logs
    assert "super-secret-key" not in logs
    assert "http" not in logs
