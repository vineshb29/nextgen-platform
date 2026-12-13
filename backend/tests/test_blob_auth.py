from app.core.blob_auth import append_sas_token_to_blob_url, blob_url_has_sas
from app.core.config import settings


def test_pre_signed_blob_url_is_not_modified(monkeypatch):
    monkeypatch.setattr(settings, "AZURE_SAS_TOKEN", "?sv=global&sig=global")
    url = "https://yourstorageaccount.blob.core.windows.net/raw-text/example.txt?sv=stored&sig=stored"

    assert blob_url_has_sas(url) is True
    assert append_sas_token_to_blob_url(url) == url


def test_unsigned_blob_url_uses_global_sas(monkeypatch):
    monkeypatch.delenv("AZURE_SAS_TOKEN__yourstorageaccount", raising=False)
    monkeypatch.delenv("AZURE_SAS_TOKEN_YOURSTORAGEACCOUNT", raising=False)
    monkeypatch.setattr(settings, "AZURE_SAS_TOKEN", "?sv=global&sig=global")

    url = "https://yourstorageaccount.blob.core.windows.net/raw-text/example.txt"
    signed = append_sas_token_to_blob_url(url)

    assert signed == f"{url}?sv=global&sig=global"


def test_per_account_sas_overrides_global(monkeypatch):
    monkeypatch.setattr(settings, "AZURE_SAS_TOKEN", "?sv=global&sig=global")
    monkeypatch.setenv("AZURE_SAS_TOKEN__yourstorageaccount", "?sv=account&sig=account")

    url = "https://yourstorageaccount.blob.core.windows.net/raw-text/example.txt"
    signed = append_sas_token_to_blob_url(url)

    assert signed == f"{url}?sv=account&sig=account"
