from __future__ import annotations

from pathlib import Path

from app.services.rag_eval import (
    compare_brain_rag_outputs,
    compare_brain_retrievers,
    evaluate_rag_case,
    evaluate_rag_cases,
    load_eval_cases,
    main,
    run_mock_brain_comparison,
    summarize_comparisons,
)


FIXTURE = Path(__file__).parent / "fixtures" / "rag_eval_cases.json"
LOCAL_EXAMPLE = Path(__file__).parent.parent / "local_rag_eval_cases.example.json"


def test_load_eval_cases():
    cases = load_eval_cases(FIXTURE)

    assert len(cases) == 10
    assert cases[0]["id"] == "tax-wht-basic"


def test_local_eval_example_cases_are_valid():
    cases = load_eval_cases(LOCAL_EXAMPLE)

    assert len(cases) >= 6
    required = {
        "id",
        "domain",
        "question",
        "expected_doc_ids",
        "must_include",
        "must_not_include",
        "expected_citation_count",
        "notes",
    }
    assert all(required <= set(case) for case in cases)
    comparisons = run_mock_brain_comparison(cases[:2])
    assert all("ready_signals" in item for item in comparisons)


def test_evaluate_rag_core_style_result():
    case = load_eval_cases(FIXTURE)[0]
    result = {
        "raw_hits": [
            {"document_id": "doc-wht-2021", "title": "Dutch WHT"},
            {"document_id": "other-doc", "title": "Other"},
        ],
        "citations": [{"title": "Dutch WHT", "url": "https://example.com/wht"}],
        "packed_context": "Dutch dividend withholding tax rules apply.",
        "metrics": {"retrieval_latency_ms": 12.5},
        "cache": {"hit": False},
    }

    metrics = evaluate_rag_case(case, result, k=2)

    assert metrics["recall_at_k"] == 1.0
    assert metrics["citation_count"] == 1
    assert metrics["citation_count_ok"] is True
    assert metrics["citation_precision_proxy"] == 1.0
    assert metrics["must_include_ok"] is True
    assert metrics["must_not_include_ok"] is True
    assert metrics["retrieval_latency_ms"] == 12.5
    assert metrics["cache_hit"] is False


def test_evaluate_search_agent_style_result():
    case = load_eval_cases(FIXTURE)[1]
    result = {
        "results": [{"id": "doc-origin-fta", "title": "FTA origin evidence"}],
        "citations": [{"source": "FTA guide"}],
        "kb_text": "Preferential origin requires documentary evidence.",
    }

    metrics = evaluate_rag_case(case, result)

    assert metrics["recall_at_k"] == 1.0
    assert metrics["must_include_ok"] is True
    assert metrics["must_not_include_ok"] is True


def test_evaluate_multiple_cases():
    cases = load_eval_cases(FIXTURE)
    results = {
        "tax-wht-basic": {
            "raw_hits": [{"document_id": "doc-wht-2021"}],
            "citations": [{"title": "Dutch WHT"}],
            "packed_context": "Dividend withholding tax.",
        },
        "trade-origin-basic": {
            "results": [{"id": "doc-origin-fta"}],
            "citations": [{"source": "FTA guide"}],
            "kb_text": "Preferential origin.",
        },
        "brain-general-rag": {
            "raw_hits": [{"document_id": "doc-client-policy"}],
            "citations": [{"title": "Client onboarding policy"}],
            "packed_context": "Client onboarding policy requires source-backed checks.",
        },
        "knowledge-hub-uploaded-doc": {
            "raw_hits": [{"document_id": "kh-doc-1"}],
            "citations": [{"title": "Uploaded memo"}],
            "packed_context": "The uploaded memo discusses participation exemption.",
        },
        "tax-memo-enrichment": {
            "raw_hits": [{"document_id": "doc-article-10a"}, {"document_id": "doc-wht-2021"}],
            "citations": [{"title": "Article 10a"}, {"title": "Dutch WHT"}],
            "packed_context": "Article 10a and withholding tax are distinct legal issues.",
        },
        "no-results": {"kb_text": "", "citations": [], "raw_hits": []},
        "brain-short-exact-tax-query": {
            "raw_hits": [{"document_id": "doc-article-10a"}],
            "citations": [{"title": "Article 10a"}],
            "packed_context": "Article 10a.",
        },
        "brain-duplicate-chunks": {
            "raw_hits": [{"document_id": "doc-duplicate-policy"}],
            "citations": [{"title": "Duplicate policy"}],
            "packed_context": "Onboarding policy.",
        },
        "brain-excessive-context": {
            "raw_hits": [{"document_id": "doc-long-tax-memo"}],
            "citations": [{"title": "Long tax memo"}],
            "packed_context": "Tax memo.",
        },
        "brain-citation-preservation": {
            "raw_hits": [{"document_id": "doc-origin-citation"}],
            "citations": [{"title": "Origin citation"}],
            "packed_context": "Preferential origin.",
        },
    }

    evaluations = evaluate_rag_cases(cases, results)

    assert [item["id"] for item in evaluations] == [
        "tax-wht-basic",
        "trade-origin-basic",
        "brain-general-rag",
        "knowledge-hub-uploaded-doc",
        "tax-memo-enrichment",
        "no-results",
        "brain-short-exact-tax-query",
        "brain-duplicate-chunks",
        "brain-excessive-context",
        "brain-citation-preservation",
    ]
    assert all(item["recall_at_k"] in (1.0, None) for item in evaluations)
    no_results = next(item for item in evaluations if item["id"] == "no-results")
    assert no_results["citation_count"] == 0
    assert no_results["must_not_include_ok"] is True


def test_compare_brain_rag_outputs_reports_size_citation_and_readiness():
    case = {
        "id": "brain-compare",
        "domain": "Tax",
        "question": "Question",
        "expected_doc_ids": ["doc-a"],
        "must_include": ["withholding tax"],
        "must_not_include": ["customs"],
    }
    old_result = {
        "kb_text": "withholding tax\n\nwithholding tax",
        "results": [{"document_id": "doc-a"}],
        "citations": [{"document_id": "doc-a", "title": "Old"}],
    }
    new_result = {
        "kb_text": "withholding tax\n\nwithholding tax",
        "packed_context": "withholding tax",
        "raw_hits": [{"document_id": "doc-a"}],
        "citations": [{"document_id": "doc-a", "title": "New"}],
        "cache": {"hit": False},
        "metrics": {"retrieval_latency_ms": 5.0},
    }

    comparison = compare_brain_rag_outputs(case, old_result, new_result)

    assert comparison["old"]["kb_text_size"] > comparison["new"]["packed_context_size"]
    assert comparison["old"]["citation_count"] == 1
    assert comparison["new"]["citation_count"] == 1
    assert comparison["packed_context_reduction"] > 0
    assert comparison["missing_expected_citations"] == []
    assert comparison["ready_signals"]["new_path_available"] is True
    assert comparison["ready_signals"]["citation_count_acceptable"] is True
    assert comparison["status"] == "pass"


def test_compare_brain_rag_outputs_fails_no_results_with_unexpected_hits():
    case = {
        "id": "no-results",
        "domain": "ESG",
        "question": "ABC-DOES-NOT-EXIST-999",
        "expect_no_results": True,
        "max_citation_count": 0,
        "max_raw_hit_count": 0,
    }
    old_result = {
        "kb_text": "broad semantic result",
        "results": [{"document_id": "irrelevant"}],
        "citations": [{"document_id": "irrelevant"}],
    }
    new_result = {
        "packed_context": "broad semantic result",
        "raw_hits": [{"document_id": "irrelevant"}],
        "citations": [{"document_id": "irrelevant"}],
    }

    comparison = compare_brain_rag_outputs(case, old_result, new_result)

    assert comparison["status"] == "fail"
    assert "unexpected_results_for_no_results_case" in comparison["reasons"]
    assert comparison["ready_signals"]["citation_count_acceptable"] is False


def test_compare_brain_rag_outputs_no_results_accepts_new_zero_when_old_overretrieves():
    case = {
        "id": "no-results",
        "domain": "ESG",
        "question": "ABC-DOES-NOT-EXIST-999",
        "expect_no_results": True,
        "max_citation_count": 0,
        "max_raw_hit_count": 0,
    }
    old_result = {
        "kb_text": "broad semantic result",
        "results": [{"document_id": "irrelevant"}],
        "citations": [{"document_id": "irrelevant"}],
    }
    new_result = {
        "packed_context": "",
        "raw_hits": [],
        "citations": [],
    }

    comparison = compare_brain_rag_outputs(case, old_result, new_result)

    assert comparison["status"] == "warn"
    assert comparison["reasons"] == ["old_unexpected_results"]
    assert comparison["ready_signals"]["new_no_results_ok"] is True
    assert comparison["ready_signals"]["old_unexpected_results"] is True
    assert comparison["ready_signals"]["citation_count_acceptable"] is True
    assert comparison["ready_signals"]["citation_count_not_worse"] is False
    assert "citation_drop" not in comparison["reasons"]


def test_compare_brain_rag_outputs_infers_legacy_no_results_case():
    case = {
        "id": "legacy-no-results",
        "domain": "ESG",
        "question": "ABC-DOES-NOT-EXIST-999",
        "expected_doc_ids": [],
        "must_include": [],
        "expected_citation_count": 0,
    }
    old_result = {
        "kb_text": "broad semantic result",
        "results": [{"document_id": "irrelevant"}],
        "citations": [{"document_id": "irrelevant"}],
    }
    new_result = {"packed_context": "", "raw_hits": [], "citations": []}

    comparison = compare_brain_rag_outputs(case, old_result, new_result)

    assert comparison["status"] == "warn"
    assert comparison["reasons"] == ["old_unexpected_results"]
    assert comparison["ready_signals"]["new_no_results_ok"] is True
    assert "citation_drop" not in comparison["reasons"]


def test_compare_brain_rag_outputs_fails_missing_must_include():
    case = {
        "id": "must-include",
        "domain": "Tax",
        "question": "Question",
        "must_include": ["withholding tax"],
    }
    old_result = {"kb_text": "withholding tax", "citations": [{"title": "Old"}]}
    new_result = {"packed_context": "unrelated context", "raw_hits": [], "citations": [{"title": "New"}]}

    comparison = compare_brain_rag_outputs(case, old_result, new_result)

    assert comparison["status"] == "fail"
    assert "missing_must_include" in comparison["reasons"]
    assert comparison["diagnostics"]["missing_must_include_terms"] == ["withholding tax"]
    assert comparison["diagnostics"]["classification"] == "packed_context_drop_issue"


def test_compare_brain_rag_outputs_warns_on_citation_drop():
    case = {
        "id": "citation-drop",
        "domain": "Tax",
        "question": "Question",
        "allowed_citation_drop": 0,
    }
    old_result = {
        "kb_text": "context",
        "citations": [{"title": "A"}, {"title": "B"}],
    }
    new_result = {
        "packed_context": "context",
        "citations": [{"title": "A"}],
    }

    comparison = compare_brain_rag_outputs(case, old_result, new_result)

    assert comparison["status"] == "warn"
    assert "citation_drop" in comparison["reasons"]
    assert comparison["ready_signals"]["citation_count_acceptable"] is False
    assert comparison["diagnostics"]["classification"] == "risky_citation_loss"


def test_compare_brain_rag_outputs_allows_configured_citation_drop():
    case = {
        "id": "citation-drop-allowed",
        "domain": "Tax",
        "question": "Question",
        "allowed_citation_drop": 1,
    }
    old_result = {
        "kb_text": "context",
        "citations": [{"title": "A"}, {"title": "B"}],
    }
    new_result = {
        "packed_context": "context",
        "citations": [{"title": "A"}],
    }

    comparison = compare_brain_rag_outputs(case, old_result, new_result)

    assert comparison["status"] == "pass"
    assert comparison["ready_signals"]["citation_count_acceptable"] is True
    assert comparison["ready_signals"]["citation_count_not_worse"] is False


def test_compare_brain_rag_outputs_fails_missing_expected_citation():
    case = {
        "id": "missing-doc",
        "domain": "Tax",
        "question": "Question",
        "expected_doc_ids": ["doc-a"],
    }
    old_result = {"kb_text": "context", "results": [{"document_id": "doc-a"}], "citations": [{"document_id": "doc-a"}]}
    new_result = {"packed_context": "context", "raw_hits": [{"document_id": "doc-b"}], "citations": [{"document_id": "doc-b"}]}

    comparison = compare_brain_rag_outputs(case, old_result, new_result)

    assert comparison["status"] == "fail"
    assert comparison["missing_expected_citations"] == ["doc-a"]
    assert "missing_expected_citations" in comparison["reasons"]


def test_summarize_comparisons_counts_statuses_and_reasons():
    rows = [
        {"status": "pass", "reasons": []},
        {"status": "warn", "reasons": ["old_unexpected_results"]},
        {"status": "fail", "reasons": ["missing_must_include", "citation_count_below_min"]},
        {"status": "skipped", "reasons": ["pending_upload_index_flow"]},
    ]

    summary = summarize_comparisons(rows)

    assert summary["total"] == 4
    assert summary["passed"] == 1
    assert summary["warned"] == 1
    assert summary["failed"] == 1
    assert summary["skipped"] == 1
    assert summary["must_include_failures"] == 1
    assert summary["citation_warnings_or_failures"] == 1
    assert summary["old_path_over_retrieved"] == 1


def test_compare_brain_rag_outputs_skips_non_required_case():
    case = {
        "id": "kh-pending",
        "domain": "Tax",
        "question": "Pending uploaded document",
        "readiness_required": False,
        "skip_reason": "pending_upload_index_flow",
    }

    comparison = compare_brain_rag_outputs(
        case,
        {"kb_text": "would otherwise fail", "citations": [{"title": "Old"}]},
        {"packed_context": "", "citations": []},
    )

    assert comparison["status"] == "skipped"
    assert comparison["reasons"] == ["pending_upload_index_flow"]
    assert comparison["diagnostics"]["classification"] == "skipped"


def test_compare_brain_retrievers_does_not_call_retrievers_for_skipped_case():
    case = {
        "id": "kh-pending",
        "domain": "Tax",
        "question": "Pending uploaded document",
        "skip": True,
        "skip_reason": "pending_upload_index_flow",
    }

    def retriever(**kwargs):
        raise AssertionError("Skipped cases should not call retrievers")

    comparison = compare_brain_retrievers(case, old_retriever=retriever, new_retriever=retriever)

    assert comparison["status"] == "skipped"
    assert comparison["reasons"] == ["pending_upload_index_flow"]


def test_compare_brain_retrievers_uses_same_question_domain_and_cache():
    case = {"id": "case", "domain": "Tax", "question": "Article 10a", "expected_doc_ids": ["doc-a"]}
    calls = []

    def old_retriever(**kwargs):
        calls.append(("old", kwargs))
        return {
            "kb_text": "Article 10a Article 10a",
            "results": [{"document_id": "doc-a"}],
            "citations": [{"document_id": "doc-a"}],
        }

    def new_retriever(**kwargs):
        calls.append(("new", kwargs))
        assert isinstance(kwargs["cache"], dict)
        return {
            "packed_context": "Article 10a",
            "raw_hits": [{"document_id": "doc-a"}],
            "citations": [{"document_id": "doc-a"}],
            "cache": {"hit": False},
        }

    comparison = compare_brain_retrievers(case, old_retriever=old_retriever, new_retriever=new_retriever)

    assert [entry[0] for entry in calls] == ["old", "new"]
    assert calls[0][1]["user_query"] == "Article 10a"
    assert calls[1][1]["domain"] == "Tax"
    assert comparison["new"]["raw_hit_count"] == 1


def test_compare_brain_retrievers_hard_failure():
    import pytest
    case = {"id": "case", "domain": "Tax", "question": "Article 10a", "expected_doc_ids": ["doc-a"]}

    def old_retriever(**kwargs):
        return {
            "kb_text": "",
            "results": [],
            "citations": [],
            "search_status": "failed",
            "search_errors": ["The given API key doesn't match service's internal, primary or secondary keys."],
            "infrastructure_failed": True,
        }

    def new_retriever(**kwargs):
         return {
            "packed_context": "",
            "raw_hits": [],
            "citations": [],
            "search_status": "success",
            "search_errors": [],
            "infrastructure_failed": False,
         }

    with pytest.raises(RuntimeError) as exc_info:
        compare_brain_retrievers(case, old_retriever=old_retriever, new_retriever=new_retriever)

    assert "RAG Evaluation aborted due to RAG infrastructure/authentication failure" in str(exc_info.value)
    assert "The given API key doesn't match" in str(exc_info.value)


def test_mock_brain_comparison_and_cli_do_not_require_live_calls(capsys):
    cases = load_eval_cases(FIXTURE)[:1]

    comparisons = run_mock_brain_comparison(cases)
    assert comparisons[0]["id"] == cases[0]["id"]
    assert comparisons[0]["packed_context_reduction"] >= 0

    assert main(["--compare-brain", "--cases", str(FIXTURE)]) == 0
    output = capsys.readouterr().out
    assert "tax-wht-basic" in output
    assert "summary" in output
