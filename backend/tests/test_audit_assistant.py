import os
import pytest
import numpy as np
import pandas as pd
import openpyxl
import io
import base64
from unittest.mock import MagicMock

from app.services import audit_assistant as aa
from app.core import llm_client
from app.core.config import Settings, settings

@pytest.fixture(autouse=True)
def mock_llm_settings(monkeypatch):
    monkeypatch.setattr(Settings, "azure_openai_base_endpoint", property(lambda s: "https://mock.openai.azure.com"))
    monkeypatch.setattr(settings, "AZURE_OPENAI_API_KEY", "mock-key")


def test_azure_client_initialization(monkeypatch):
    # Verify that it initialises correctly when keys are present
    client = aa._AzureClient()
    assert client is not None


def test_azure_client_initialization_fails_when_keys_missing(monkeypatch):
    monkeypatch.setattr(settings, "AZURE_OPENAI_API_KEY", "")
    with pytest.raises(aa.AuditAssistantError, match="AZURE_OPENAI_API_KEY is missing"):
        aa._AzureClient()


def test_azure_client_embeddings(monkeypatch):
    called = []
    def mock_embed_batch(texts, cache=True, model=None):
        called.append(texts)
        # Return dummy embeddings of size 3072 for two texts
        return [[0.1] * 3072, [0.2] * 3072]

    monkeypatch.setattr(llm_client, "embed_batch", mock_embed_batch)

    client = aa._AzureClient()
    vecs = client.embeddings(["hello", "world"])
    assert vecs.shape == (2, 3072)
    assert called == [["hello", "world"]]


def test_azure_client_chat_delegates_to_llm_client(monkeypatch):
    called = []
    def mock_chat_for_purpose(*args, **kwargs):
        called.append(kwargs)
        return "fake chat output"

    monkeypatch.setattr(llm_client, "chat_for_purpose", mock_chat_for_purpose)

    client = aa._AzureClient()
    
    # 1. Answer purpose
    res1 = client.chat("System guidelines", "What is the capital of France?")
    assert res1 == "fake chat output"
    assert called[-1]["purpose"] == "answer"
    assert called[-1]["json_mode"] is False

    # 2. Fast JSON purpose (auto-detected from system instructions)
    res2 = client.chat("Return structured JSON matching schema", "Return items")
    assert res2 == "fake chat output"
    assert called[-1]["purpose"] == "fast_json"
    assert called[-1]["json_mode"] is True


def test_run_audit_assistant_pipeline_integration(monkeypatch):
    # Mock embeddings to return fixed vectors
    def mock_embed_batch(texts, cache=True, model=None):
        # We need to support single item query_vector requests or batch requests
        return [[0.1] * 3072 for _ in texts]

    monkeypatch.setattr(llm_client, "embed_batch", mock_embed_batch)

    # Mock chat to return JSON inherent risks list or general answer
    def mock_chat_for_purpose(*args, **kwargs):
        if kwargs["purpose"] == "fast_json":
            # This is the risks JSON list
            return (
                '['
                '  {"risk_type": "Liquidity Risk", '
                '   "Fraud Risk Factor?": "No", '
                '   "Internal Controls": "Strong controls", '
                '   "Likelihood": "Low", '
                '   "Likelihood Explanation": "Stable assets", '
                '   "Material Quantitative Impact?": "Low", '
                '   "Impact Explanation": "Minimal impact", '
                '   "Conclusion": "Low overall risk", '
                '   "SR?": "No SR"}'
                ']'
            )
        else:
            # This is standard QA answers
            return "Answer paragraph.\n[1] https://sources.com/ref"

    monkeypatch.setattr(llm_client, "chat_for_purpose", mock_chat_for_purpose)

    # Create dummy in-memory excel workbooks
    # 1. variables_workbook containing sheet "1300"
    wb1300 = openpyxl.Workbook()
    ws1300 = wb1300.active
    ws1300.title = "1300"
    ws1300.append(["#", "Question", "Best practice answer", "Generated answer", "Sources"])
    ws1300.append([1.0, "What is the liquidity status?", "High liquidity buffer", "", ""])
    
    buf1300 = io.BytesIO()
    wb1300.save(buf1300)
    variables_workbook_bytes = buf1300.getvalue()

    # 2. template_workbook containing sheet "Memo"
    wb_memo = openpyxl.Workbook()
    ws_memo = wb_memo.active
    ws_memo.title = "Memo"
    # Populate at least 40 rows and 15 columns of dummy values so pandas does not truncate them
    for r in range(1, 50):
        ws_memo.append(["dummy"] * 15)
    
    buf_memo = io.BytesIO()
    wb_memo.save(buf_memo)
    template_workbook_bytes = buf_memo.getvalue()

    # Create empty public and client doc PDF lists (we mock them as empty for speed, or pass basic bytes)
    # The pdf loader will raise exception if bytes are not valid PDFs, let's mock _load_pdf_text to skip pdfplumber
    monkeypatch.setattr(aa, "_load_pdf_text", lambda name, data: "Mocked text context")

    result = aa.run_audit_assistant_pipeline(
        public_docs=[("pub1.pdf", b"abc")],
        client_docs=[("cli1.pdf", b"def")],
        variables_workbook=variables_workbook_bytes,
        template_workbook=template_workbook_bytes,
        company_name="TestCorp",
        audit_year="2025",
        chunk_size=100,
        chunk_overlap=10,
        top_k=2
    )

    assert isinstance(result, aa.AuditAssistantResult)
    assert "Processed 1 questions" in result.message
    assert "risks" in result.message.lower()
    assert len(result.workbooks) == 2
    assert result.workbooks[0].filename == "1300_only.xlsx"
    assert result.workbooks[1].filename == "Memo_only.xlsx"
    
    # Verify workbooks content can be base64-decoded
    assert base64.b64decode(result.workbooks[0].content_b64) is not None
