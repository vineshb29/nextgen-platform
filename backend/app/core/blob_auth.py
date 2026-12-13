from __future__ import annotations

import os
import re
from urllib.parse import parse_qsl, urlparse, urlunparse

from app.core.config import settings


def _normalized_env_suffix(value: str) -> str:
    return re.sub(r"[^A-Z0-9]+", "_", str(value or "").upper()).strip("_")


def blob_url_has_sas(blob_url: str) -> bool:
    parsed = urlparse(str(blob_url or "").strip())
    if not parsed.scheme or not parsed.netloc:
        return False
    query_keys = {key.strip().lower() for key, _ in parse_qsl(parsed.query, keep_blank_values=True)}
    return "sv" in query_keys and "sig" in query_keys


def storage_account_from_blob_url(blob_url: str) -> str:
    host = (urlparse(str(blob_url or "").strip()).hostname or "").strip().lower()
    if host.endswith(".blob.core.windows.net"):
        return host.split(".", 1)[0].strip().lower()
    return ""


def resolve_sas_token_for_blob_url(blob_url: str) -> str:
    account = storage_account_from_blob_url(blob_url)
    if account:
        candidates = [
            f"AZURE_SAS_TOKEN__{account}",
            f"AZURE_SAS_TOKEN__{_normalized_env_suffix(account)}",
            f"AZURE_SAS_TOKEN_{_normalized_env_suffix(account)}",
        ]
        for env_name in candidates:
            token = str(os.getenv(env_name, "") or "").strip()
            if token:
                return token
    return str(getattr(settings, "AZURE_SAS_TOKEN", "") or "").strip()


def append_sas_token_to_blob_url(blob_url: str) -> str:
    source_url = str(blob_url or "").strip()
    if not source_url or blob_url_has_sas(source_url):
        return source_url

    sas_token = resolve_sas_token_for_blob_url(source_url)
    if not sas_token:
        return source_url

    clean_token = sas_token.lstrip("?").strip()
    if not clean_token:
        return source_url

    parsed = urlparse(source_url)
    query = f"{parsed.query}&{clean_token}" if parsed.query else clean_token
    return urlunparse(parsed._replace(query=query))
