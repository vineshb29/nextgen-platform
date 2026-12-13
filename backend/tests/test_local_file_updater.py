import os
import tempfile

import openpyxl
import pytest
from docx import Document

from app.core import llm_client
from app.core.config import settings
from app.services import local_file_updater as lfu


def mock_llm_settings(monkeypatch):
    monkeypatch.setattr(settings, "AZURE_OPENAI_API_KEY", "mock-key")
    monkeypatch.setattr(
        type(settings),
        "azure_openai_base_endpoint",
        property(lambda self: "https://mock.openai.azure.com"),
    )


def block_direct_requests(monkeypatch):
    def fail_direct_request(*args, **kwargs):
        raise AssertionError("requests.post should not be used by local_file_updater LLM paths")

    monkeypatch.setattr(lfu.requests, "post", fail_direct_request)


def test_ask_variable_list_uses_llm_client_and_parses_rows(monkeypatch):
    mock_llm_settings(monkeypatch)
    block_direct_requests(monkeypatch)

    calls = []

    def fake_chat_for_purpose(*args, **kwargs):
        calls.append(kwargs)
        assert kwargs["purpose"] == "fast_json"
        assert kwargs.get("json_mode") is True
        return (
            '[{"variable_name": "SECTION:Intro", '
            '"old_value": "Introduction", '
            '"prompt": "Rewrite this section", '
            '"new_value": "Updated intro"}]'
        )

    monkeypatch.setattr(llm_client, "chat_for_purpose", fake_chat_for_purpose)

    rows = lfu.ask_variable_list("Introduction")

    assert len(rows) == 1
    assert rows[0].variable_name == "SECTION:Intro"
    assert rows[0].old_value == "Introduction"
    assert rows[0].prompt == "Rewrite this section"
    assert rows[0].new_value == "Updated intro"
    assert len(calls) == 1


def test_ask_variable_list_retries_until_parseable_json(monkeypatch):
    mock_llm_settings(monkeypatch)
    block_direct_requests(monkeypatch)

    calls = {"count": 0}

    def fake_chat_for_purpose(*args, **kwargs):
        calls["count"] += 1
        assert kwargs["purpose"] == "fast_json"
        assert kwargs.get("json_mode") is True

        if calls["count"] < 3:
            return "invalid json {"

        return (
            '[{"variable_name": "test", '
            '"old_value": "old", '
            '"prompt": "", '
            '"new_value": "new"}]'
        )

    monkeypatch.setattr(llm_client, "chat_for_purpose", fake_chat_for_purpose)

    rows = lfu.ask_variable_list("some context", wait_seconds=0.01, max_retries=5)

    assert len(rows) == 1
    assert rows[0].variable_name == "test"
    assert calls["count"] == 3


def test_ask_variable_list_returns_empty_when_llm_not_configured(monkeypatch):
    monkeypatch.setattr(settings, "AZURE_OPENAI_API_KEY", "")
    monkeypatch.setattr(
        type(settings),
        "azure_openai_base_endpoint",
        property(lambda self: ""),
    )

    called = False

    def fake_chat_for_purpose(*args, **kwargs):
        nonlocal called
        called = True
        return "[]"

    monkeypatch.setattr(llm_client, "chat_for_purpose", fake_chat_for_purpose)

    rows = lfu.ask_variable_list("some context", wait_seconds=0.01, max_retries=1)

    assert rows == []
    assert called is False


def test_fill_excel_prompts_uses_llm_client_and_caches_duplicate_inputs(monkeypatch):
    mock_llm_settings(monkeypatch)
    block_direct_requests(monkeypatch)

    lfu.clear_request_caches()

    calls = {"count": 0}

    def fake_chat_for_purpose(*args, **kwargs):
        calls["count"] += 1
        assert kwargs["purpose"] == "answer"
        return f"processed_{calls['count']}"

    monkeypatch.setattr(llm_client, "chat_for_purpose", fake_chat_for_purpose)

    value_1 = lfu.fill_excel_prompts(
        prompt="Update the value",
        context="Relevant context",
        old_value="Old value",
        variable_name="Variable name",
    )
    value_2 = lfu.fill_excel_prompts(
        prompt="Update the value",
        context="Relevant context",
        old_value="Old value",
        variable_name="Variable name",
    )

    assert value_1 == "processed_1"
    assert value_2 == "processed_1"
    assert calls["count"] == 1


def test_fill_excel_prompts_returns_old_value_on_llm_error(monkeypatch):
    mock_llm_settings(monkeypatch)
    block_direct_requests(monkeypatch)

    lfu.clear_request_caches()

    def fake_chat_for_purpose(*args, **kwargs):
        raise RuntimeError("mock llm failure")

    monkeypatch.setattr(llm_client, "chat_for_purpose", fake_chat_for_purpose)

    value = lfu.fill_excel_prompts(
        prompt="Update this",
        context="Context",
        old_value="Original value",
        variable_name="Some variable",
    )

    assert value == "Original value"


def test_suggest_variable_name_uses_llm_client_and_caches_duplicate_inputs(monkeypatch):
    mock_llm_settings(monkeypatch)
    block_direct_requests(monkeypatch)

    lfu.clear_request_caches()

    calls = {"count": 0}

    def fake_chat_for_purpose(*args, **kwargs):
        calls["count"] += 1
        assert kwargs["purpose"] == "fast_json"
        return f"Suggested Name {calls['count']}"

    monkeypatch.setattr(llm_client, "chat_for_purpose", fake_chat_for_purpose)

    name_1 = lfu.suggest_variable_name_from_context(
        old_value="2023",
        hint="fiscal year",
        context="The report relates to fiscal year 2023.",
    )
    name_2 = lfu.suggest_variable_name_from_context(
        old_value="2023",
        hint="fiscal year",
        context="The report relates to fiscal year 2023.",
    )

    assert name_1 == "Suggested Name 1"
    assert name_2 == "Suggested Name 1"
    assert calls["count"] == 1


def test_suggest_variable_name_falls_back_when_llm_not_configured(monkeypatch):
    monkeypatch.setattr(settings, "AZURE_OPENAI_API_KEY", "")
    monkeypatch.setattr(
        type(settings),
        "azure_openai_base_endpoint",
        property(lambda self: ""),
    )

    lfu.clear_request_caches()

    name = lfu.suggest_variable_name_from_context(
        old_value="2023",
        hint="fiscal year",
        context="The report relates to fiscal year 2023.",
    )

    assert name == "fiscal year"


def test_find_relevant_variables_integration_uses_llm_client(monkeypatch):
    mock_llm_settings(monkeypatch)
    block_direct_requests(monkeypatch)

    calls = []

    def fake_chat_for_purpose(*args, **kwargs):
        calls.append(kwargs)

        # ask_variable_list path
        if kwargs.get("json_mode") is True:
            return (
                '[{"variable_name": "VAR_CEO", '
                '"old_value": "John Doe", '
                '"prompt": "", '
                '"new_value": "Jane Smith"}]'
            )

        # suggest_variable_name_from_context path for regex-detected values
        if kwargs["purpose"] == "fast_json":
            return "Fiscal Year"

        # fill_excel_prompts path, if reached
        if kwargs["purpose"] == "answer":
            return "Mocked Answer"

        return "default"

    monkeypatch.setattr(llm_client, "chat_for_purpose", fake_chat_for_purpose)

    tmp_transcript_path = None
    doc_path = None
    filled_excel_path = None

    try:
        with tempfile.NamedTemporaryFile(delete=False, suffix=".docx") as tmp_transcript:
            tmp_transcript_path = tmp_transcript.name

        doc = Document()
        doc.add_paragraph("The CEO John Doe presented the annual results for FY2023.")
        doc.save(tmp_transcript_path)

        files = {"transcript": tmp_transcript_path}

        doc_path, filled_excel_path = lfu.find_relevant_variables(files)

        assert os.path.exists(doc_path)
        assert os.path.exists(filled_excel_path)

        wb = openpyxl.load_workbook(filled_excel_path)
        ws = wb.active

        assert ws.max_row >= 2

        first_data_row = [ws.cell(row=2, column=col).value for col in range(1, 6)]

        assert first_data_row[0] == "VAR_CEO"
        assert first_data_row[1] == "John Doe"
        assert first_data_row[2] in ("", None)
        assert first_data_row[3] == "Jane Smith"

        assert any(call["purpose"] == "fast_json" for call in calls)

    finally:
        for path in [tmp_transcript_path, doc_path, filled_excel_path]:
            if path and os.path.exists(path):
                os.unlink(path)


def test_configure_updates_settings_singleton_and_globals(monkeypatch):
    mock_llm_settings(monkeypatch)
    
    # Store initial settings
    initial_key = settings.AZURE_OPENAI_API_KEY
    initial_endpoint = str(settings.AZURE_OPENAI_ENDPOINT)

    try:
        # Call configure with custom values
        lfu.configure("custom-api-key", "https://custom.endpoint/openai/deployments/model/chat/completions")

        # Verify globals are updated
        assert lfu.API_KEY == "custom-api-key"
        assert lfu.API_ENDPOINT == "https://custom.endpoint/openai/deployments/model/chat/completions"

        # Verify shared settings are updated dynamically
        assert settings.AZURE_OPENAI_API_KEY == "custom-api-key"
        assert "custom.endpoint" in str(settings.AZURE_OPENAI_ENDPOINT)

    finally:
        # Restore initial settings
        monkeypatch.setattr(settings, "AZURE_OPENAI_API_KEY", initial_key)
        monkeypatch.setattr(settings, "AZURE_OPENAI_ENDPOINT", initial_endpoint)
