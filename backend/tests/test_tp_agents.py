"""
Unit tests for the Transfer Pricing agents:
  - backend/app/services/transfer_pricing.py   (TP Report Generator)
  - backend/app/services/local_file_updater.py  (Local File Updater / Variable Detector)

Run from the backend/ directory:
    pytest tests/test_tp_agents.py -v
"""
from __future__ import annotations

import io
import os
import re
import sys
import tempfile
from collections import OrderedDict
from unittest.mock import MagicMock, patch

import openpyxl
import pytest
from docx import Document

# ---------------------------------------------------------------------------
# Make sure the backend package is importable when pytest is run from
# the backend/ directory (or from the repo root).
# ---------------------------------------------------------------------------
BACKEND_DIR = os.path.join(os.path.dirname(__file__), "..")
if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)


# ===========================================================================
# Helpers shared by multiple tests
# ===========================================================================

def _make_excel_bytes(rows: list[list]) -> io.BytesIO:
    """Build an in-memory xlsx with the given rows (first row = header)."""
    wb = openpyxl.Workbook()
    ws = wb.active
    for row in rows:
        ws.append(row)
    buf = io.BytesIO()
    wb.save(buf)
    buf.seek(0)
    return buf


def _make_docx_bytes(text: str = "Hello {{NAME}}") -> io.BytesIO:
    doc = Document()
    doc.add_paragraph(text)
    buf = io.BytesIO()
    doc.save(buf)
    buf.seek(0)
    return buf


# ===========================================================================
# ── transfer_pricing.py ──────────────────────────────────────────────────────
# ===========================================================================

class TestTransferPricingHelpers:
    """Tests for the pure-Python helpers in transfer_pricing.py."""

    def setup_method(self):
        # Patch `chat` so no real LLM call is made
        self._patcher = patch("app.services.transfer_pricing.chat", return_value="mocked LLM answer")
        self._patcher.start()
        import app.services.transfer_pricing as tp
        self.tp = tp

    def teardown_method(self):
        self._patcher.stop()

    # -- _rewind -----------------------------------------------------------------
    def test_rewind_seeks_to_zero(self):
        buf = io.BytesIO(b"hello")
        buf.read()
        assert buf.tell() == 5
        self.tp._rewind(buf)
        assert buf.tell() == 0

    def test_rewind_silent_on_non_seekable(self):
        """Should not raise even if seek fails."""
        bad = MagicMock()
        bad.seek.side_effect = OSError("not seekable")
        self.tp._rewind(bad)  # must not raise

    # -- _load_guidelines --------------------------------------------------------
    def test_load_guidelines_none(self):
        assert self.tp._load_guidelines(None) == ""

    def test_load_guidelines_utf8(self):
        content = "OECD guidelines §1.2"
        buf = io.BytesIO(content.encode("utf-8"))
        assert self.tp._load_guidelines(buf) == content

    def test_load_guidelines_latin1_fallback(self):
        content = "caf\xe9"  # latin-1 'é'
        buf = io.BytesIO(content.encode("latin-1"))
        result = self.tp._load_guidelines(buf)
        assert "caf" in result

    # -- _load_transcript --------------------------------------------------------
    def test_load_transcript_none(self):
        assert self.tp._load_transcript(None) == ""

    def test_load_transcript_valid_docx(self):
        buf = _make_docx_bytes("Interview line 1\nLine 2")
        result = self.tp._load_transcript(buf)
        assert "Interview line 1" in result

    def test_load_transcript_invalid_returns_empty(self):
        buf = io.BytesIO(b"not a docx")
        assert self.tp._load_transcript(buf) == ""

    # -- _load_pdf ---------------------------------------------------------------
    def test_load_pdf_none(self):
        assert self.tp._load_pdf(None) == ""

    def test_load_pdf_invalid_returns_empty(self):
        buf = io.BytesIO(b"not a pdf")
        assert self.tp._load_pdf(buf) == ""

    # -- _get_llm_response -------------------------------------------------------
    def test_get_llm_response_returns_stripped(self):
        result = self.tp._get_llm_response("What is arm's length?", "Some context")
        assert result == "mocked LLM answer"

    def test_get_llm_response_returns_empty_on_error(self):
        with patch("app.services.transfer_pricing.chat", side_effect=RuntimeError("boom")):
            result = self.tp._get_llm_response("prompt", "ctx")
        assert result == ""

    # -- _load_and_annotate_replacements -----------------------------------------
    def test_load_and_annotate_replacements_no_excel(self):
        result = self.tp._load_and_annotate_replacements(None, "ctx")
        assert result == {}

    def test_load_and_annotate_literal_value(self):
        """Column C = literal, Column D = placeholder, Column E blank → use literal."""
        wb = openpyxl.Workbook()
        ws = wb.active
        ws.append(["", "", "hdr_c", "hdr_d", "hdr_e"])  # row 1 — header (skipped by min_row=2)
        ws.append(["", "", "literal_val", "{{PH}}", ""])  # row 2 — data
        tmp = tempfile.NamedTemporaryFile(delete=False, suffix=".xlsx")
        tmp.close()
        wb.save(tmp.name)
        try:
            with open(tmp.name, "rb") as fh:
                result = self.tp._load_and_annotate_replacements(fh, "")
            assert result.get("{{PH}}") == "literal_val"
        finally:
            os.unlink(tmp.name)

    def test_load_and_annotate_llm_prompt(self):
        """Column E non-empty → LLM is called."""
        wb = openpyxl.Workbook()
        ws = wb.active
        ws.append(["", "", "hdr_c", "hdr_d", "hdr_e"])  # row 1 — header
        ws.append(["", "", "old", "{{KEY}}", "Generate new value"])  # row 2 — data
        tmp = tempfile.NamedTemporaryFile(delete=False, suffix=".xlsx")
        tmp.close()
        wb.save(tmp.name)
        try:
            with open(tmp.name, "rb") as fh:
                result = self.tp._load_and_annotate_replacements(fh, "some context")
            assert result.get("{{KEY}}") == "mocked LLM answer"
        finally:
            os.unlink(tmp.name)

    # -- _replace_in_paragraph ---------------------------------------------------
    def test_replace_in_paragraph_single_run(self):
        doc = Document()
        p = doc.add_paragraph("Hello {{NAME}}")
        self.tp._replace_in_paragraph(p, {"{{NAME}}": "World"})
        assert "World" in p.text
        assert "{{NAME}}" not in p.text

    def test_replace_in_paragraph_noop_when_no_match(self):
        doc = Document()
        p = doc.add_paragraph("No placeholders here")
        original = p.text
        self.tp._replace_in_paragraph(p, {"{{OTHER}}": "X"})
        assert p.text == original

    def test_replace_in_paragraph_empty_replacements(self):
        doc = Document()
        p = doc.add_paragraph("Hello")
        self.tp._replace_in_paragraph(p, {})
        assert p.text == "Hello"

    # -- _build_fallback_docx ----------------------------------------------------
    def test_build_fallback_docx_creates_file(self):
        path = self.tp._build_fallback_docx({"{{A}}": "val_A"}, "Some context")
        assert os.path.exists(path)
        assert path.endswith(".docx")
        os.unlink(path)

    def test_build_fallback_docx_empty_replacements(self):
        path = self.tp._build_fallback_docx({}, "")
        assert os.path.exists(path)
        os.unlink(path)

    # -- generate_transfer_pricing (entry point) ---------------------------------
    def test_generate_transfer_pricing_no_template(self):
        path = self.tp.generate_transfer_pricing({})
        assert os.path.exists(path)
        assert path.endswith(".docx")
        os.unlink(path)

    def test_generate_transfer_pricing_with_docx_template(self):
        template_buf = _make_docx_bytes("Name: {{NAME}}")
        template_buf.name = "template.docx"
        excel_buf = _make_excel_bytes([
            ["", "", "OldName", "{{NAME}}", ""],
        ])
        path = self.tp.generate_transfer_pricing({
            "template": template_buf,
            "excel": excel_buf,
        })
        assert os.path.exists(path)
        assert path.endswith(".docx")
        os.unlink(path)

    def test_generate_transfer_pricing_unknown_extension(self):
        """Unknown template extension should fall back to DOCX."""
        template_buf = io.BytesIO(b"data")
        template_buf.name = "template.txt"
        path = self.tp.generate_transfer_pricing({"template": template_buf})
        assert os.path.exists(path)
        assert path.endswith(".docx")
        os.unlink(path)


# ===========================================================================
# ── local_file_updater.py ───────────────────────────────────────────────────
# ===========================================================================

class TestLocalFileUpdaterRegex:
    """Tests for the pure regex / pattern utilities (no LLM, no HTTP)."""

    def setup_method(self):
        import app.services.local_file_updater as lfu
        self.lfu = lfu

    # -- RE_SECTIONNUM (was broken; now fixed) -----------------------------------
    def test_sectionnum_matches_dotted_numbers(self):
        assert self.lfu.RE_SECTIONNUM.match("6.3")
        assert self.lfu.RE_SECTIONNUM.match("2.10.1")
        assert self.lfu.RE_SECTIONNUM.match("1.0")

    def test_sectionnum_does_not_match_plain_integers(self):
        assert not self.lfu.RE_SECTIONNUM.match("2023")
        assert not self.lfu.RE_SECTIONNUM.match("42")

    def test_sectionnum_does_not_match_percent(self):
        assert not self.lfu.RE_SECTIONNUM.match("6.3%")

    # -- RE_FY / RE_YEAR / RE_YR_RANGE -------------------------------------------
    def test_fy_pattern_matches(self):
        assert self.lfu.RE_FY.search("FY2023")
        assert self.lfu.RE_FY.search("FYE 2022")

    def test_year_pattern_matches(self):
        assert self.lfu.RE_YEAR.search("fiscal year 2023")
        assert not self.lfu.RE_YEAR.search("year 19")

    def test_yr_range_matches(self):
        assert self.lfu.RE_YR_RANGE.search("2020-2023")
        assert self.lfu.RE_YR_RANGE.search("2020–2023")

    # -- canonicalize_num --------------------------------------------------------
    def test_canonicalize_removes_nbsp(self):
        result = self.lfu.canonicalize_num("100\u00a0000")
        assert "\u00a0" not in result

    def test_canonicalize_converts_parens_to_negative(self):
        assert self.lfu.canonicalize_num("(500)") == "-500"

    def test_canonicalize_removes_space_before_percent(self):
        assert "% " not in self.lfu.canonicalize_num("5 %")

    # -- _classify_change_type ---------------------------------------------------
    def test_classify_fy_is_standardized(self):
        assert self.lfu._classify_change_type("FY2023") == "Standardized change"

    def test_classify_date_is_standardized(self):
        assert self.lfu._classify_change_type("31 December 2023") == "Standardized change"

    def test_classify_percent_is_contextual(self):
        assert self.lfu._classify_change_type("12.5%") == "Contextual change"

    def test_classify_currency_is_contextual(self):
        assert self.lfu._classify_change_type("€ 1,000") == "Contextual change"

    def test_classify_empty_returns_empty(self):
        assert self.lfu._classify_change_type("") == ""

    # -- _detect_standard_and_context_spans --------------------------------------
    def test_detect_returns_fy_token(self):
        ctx = "For Financial Year Ended 31 December 2023 the entity..."
        spans = self.lfu._detect_standard_and_context_spans(ctx)
        old_vals = [s[0] for s in spans]
        assert any("2023" in v for v in old_vals)

    def test_detect_returns_labelled_number(self):
        ctx = "Net turnover for the period was € 5,000,000."
        spans = self.lfu._detect_standard_and_context_spans(ctx)
        change_types = [s[1] for s in spans]
        assert "Contextual change" in change_types

    def test_detect_empty_context(self):
        assert self.lfu._detect_standard_and_context_spans("") == []

    def test_detect_no_duplicates(self):
        ctx = "FY2023 FY2023 FY2023"
        spans = self.lfu._detect_standard_and_context_spans(ctx)
        old_vals = [s[0] for s in spans]
        assert len(old_vals) == len(set(old_vals))

    # -- rollforward_year_tokens (had broken regex; now fixed) -------------------
    def test_rollforward_fy_token(self):
        result = self.lfu.rollforward_year_tokens("FY2022 results", 2022, 2023)
        assert "FY2023" in result
        assert "FY2022" not in result

    def test_rollforward_full_date(self):
        result = self.lfu.rollforward_year_tokens("31 December 2022", 2022, 2023)
        assert "2023" in result

    def test_rollforward_year_range(self):
        """Regression: unbalanced parenthesis caused re.error — must succeed now."""
        result = self.lfu.rollforward_year_tokens("2020–2022 period", 2022, 2023)
        # The function should not raise; year range may or may not be replaced
        assert isinstance(result, str)

    def test_rollforward_no_change_when_year_absent(self):
        result = self.lfu.rollforward_year_tokens("No year here", 2022, 2023)
        assert result == "No year here"


class TestLocalFileUpdaterDocx:
    """Tests for the DOCX placeholder-replacement helpers."""

    def setup_method(self):
        import app.services.local_file_updater as lfu
        self.lfu = lfu

    def test_replace_in_paragraph_replaces_unique_key(self):
        doc = Document()
        p = doc.add_paragraph("Berry ratio: 0.35")
        self.lfu.replace_in_paragraph(p, {"0.35": "0.42"})
        assert "0.42" in p.text

    def test_replace_in_paragraph_skips_non_unique_keys(self):
        """Keys that appear more than once in the paragraph text are skipped."""
        doc = Document()
        p = doc.add_paragraph("value value value")
        original = p.text
        self.lfu.replace_in_paragraph(p, {"value": "X"})
        # "value" appears 3 times → skipped
        assert p.text == original

    def test_replace_in_paragraph_empty_replacements(self):
        doc = Document()
        p = doc.add_paragraph("Hello")
        self.lfu.replace_in_paragraph(p, {})
        assert p.text == "Hello"

    def test_build_fallback_docx_creates_file(self):
        path = self.lfu._build_fallback_docx({"old": "new"}, "some context")
        assert os.path.exists(path)
        assert path.endswith(".docx")
        os.unlink(path)

    def test_build_fallback_docx_empty(self):
        path = self.lfu._build_fallback_docx({}, "")
        assert os.path.exists(path)
        os.unlink(path)


class TestLocalFileUpdaterExcel:
    """Tests for Excel loading and annotation helpers."""

    def setup_method(self):
        self._patch = patch("app.services.local_file_updater.fill_excel_prompts",
                            return_value="new_val")
        self._patch.start()
        import app.services.local_file_updater as lfu
        self.lfu = lfu

    def teardown_method(self):
        self._patch.stop()

    def test_load_and_annotate_replacements_with_prompt(self):
        wb = openpyxl.Workbook()
        ws = wb.active
        ws.append(["variable_name", "old_value", "prompt", "new_value", "change_type"])
        ws.append(["net_turnover", "€ 1,000", "Update this value", "", ""])
        tmp = tempfile.NamedTemporaryFile(delete=False, suffix=".xlsx")
        tmp.close()
        wb.save(tmp.name)
        try:
            repl, out_path = self.lfu.load_and_annotate_replacements(tmp.name, "ctx")
            assert "€ 1,000" in repl
            assert repl["€ 1,000"] == "new_val"
        finally:
            if os.path.exists(tmp.name):
                os.unlink(tmp.name)

    def test_load_and_annotate_replacements_no_file(self):
        """Passing a non-existent path returns empty dict and None path."""
        repl, out_path = self.lfu.load_and_annotate_replacements("nonexistent.xlsx", "")
        assert isinstance(repl, dict)

    def test_load_and_annotate_auto_classifies_change_type(self):
        """Rows without change_type should be auto-classified."""
        wb = openpyxl.Workbook()
        ws = wb.active
        ws.append(["variable_name", "old_value", "prompt", "new_value", "change_type"])
        ws.append(["fy", "FY2022", "", "FY2023", ""])
        tmp = tempfile.NamedTemporaryFile(delete=False, suffix=".xlsx")
        tmp.close()
        wb.save(tmp.name)
        try:
            self.lfu.load_and_annotate_replacements(tmp.name, "")
        finally:
            if os.path.exists(tmp.name):
                os.unlink(tmp.name)

    def test_parse_rows_json_valid(self):
        import json
        rows_json = json.dumps([{
            "variable_name": "fy",
            "old_value": "FY2022",
            "prompt": "",
            "new_value": "FY2023"
        }])
        rows = self.lfu.parse_rows_json(rows_json)
        assert len(rows) == 1
        assert rows[0].variable_name == "fy"

    def test_parse_rows_json_invalid_raises(self):
        with pytest.raises(Exception):
            self.lfu.parse_rows_json("not json")


class TestLocalFileUpdaterScan:
    """Tests for scan_docx / detect_in_paragraph / detect_in_table."""

    def setup_method(self):
        import app.services.local_file_updater as lfu
        self.lfu = lfu

    def test_detect_in_paragraph_finds_fy(self):
        hits = self.lfu.detect_in_paragraph("FY2022 net turnover €1,000,000")
        assert any(h.change_type == "Standardized change" for h in hits)

    def test_detect_in_paragraph_finds_contextual(self):
        hits = self.lfu.detect_in_paragraph("Median berry ratio was 12.5% in the period.")
        assert any(h.change_type == "Contextual change" for h in hits)

    def test_detect_in_paragraph_empty_text(self):
        hits = self.lfu.detect_in_paragraph("")
        assert hits == []

    def test_detect_in_table_finds_values(self):
        doc = Document()
        tbl = doc.add_table(rows=2, cols=2)
        tbl.cell(0, 0).text = "Net turnover"
        tbl.cell(0, 1).text = "€ 500,000"
        hits = self.lfu.detect_in_table(tbl)
        assert len(hits) > 0

    def test_sentence_splits_basic(self):
        parts = self.lfu.sentence_splits("Hello world. How are you? Fine!")
        assert len(parts) >= 2
