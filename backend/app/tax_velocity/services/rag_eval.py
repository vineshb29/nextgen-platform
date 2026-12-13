from __future__ import annotations

import argparse
import json
import time
from pathlib import Path
from typing import Any, Callable, Dict, Iterable, List, Optional


def load_eval_cases(path: str | Path) -> List[Dict[str, Any]]:
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    if not isinstance(data, list):
        raise ValueError("RAG eval cases must be a JSON list")
    return [case for case in data if isinstance(case, dict)]


def _as_list(value: Any) -> List[Any]:
    if value is None:
        return []
    if isinstance(value, list):
        return value
    if isinstance(value, tuple):
        return list(value)
    return [value]


def _text_contains_all(text: str, needles: Iterable[str]) -> bool:
    haystack = (text or "").lower()
    return all(str(needle).lower() in haystack for needle in needles if str(needle).strip())


def _text_contains_any(text: str, needles: Iterable[str]) -> bool:
    haystack = (text or "").lower()
    return any(str(needle).lower() in haystack for needle in needles if str(needle).strip())


def _terms_presence(text: str, terms: Iterable[str]) -> Dict[str, bool]:
    haystack = (text or "").lower()
    return {
        str(term): str(term).lower() in haystack
        for term in terms
        if str(term).strip()
    }


def _missing_terms(text: str, terms: Iterable[str]) -> List[str]:
    presence = _terms_presence(text, terms)
    return [term for term, present in presence.items() if not present]


def _doc_id(hit: Dict[str, Any]) -> Optional[str]:
    for key in ("doc_id", "document_id", "id", "chunk_id", "source", "url", "title"):
        value = hit.get(key)
        if value:
            return str(value)
    return None


def _raw_hits(result: Dict[str, Any]) -> List[Dict[str, Any]]:
    hits = result.get("raw_hits") or result.get("results") or []
    return [hit for hit in hits if isinstance(hit, dict)]


def _citations(result: Dict[str, Any]) -> List[Dict[str, Any]]:
    citations = result.get("citations") or []
    return [citation for citation in citations if isinstance(citation, dict)]


def _context_text(result: Dict[str, Any], *, prefer_packed: bool = True) -> str:
    if prefer_packed:
        return result.get("packed_context") or result.get("kb_text") or ""
    return result.get("kb_text") or result.get("packed_context") or ""


def _fingerprint_blocks(text: str) -> List[str]:
    blocks = [block.strip() for block in text.split("\n\n") if block.strip()]
    seen: set[str] = set()
    fingerprints: List[str] = []
    for block in blocks:
        cleaned = " ".join(block.lower().split())
        fingerprint = f"{cleaned[:300]}:{len(cleaned)}"
        fingerprints.append(fingerprint)
        seen.add(fingerprint)
    return fingerprints


def _citation_key(citation: Dict[str, Any]) -> str:
    for key in ("document_id", "doc_id", "id", "chunk_id", "url", "source", "title"):
        value = citation.get(key)
        if value:
            return str(value)
    return str(citation)


def _safe_preview(text: str, *, limit: int = 180) -> str:
    cleaned = " ".join((text or "").split())
    if len(cleaned) <= limit:
        return cleaned
    return f"{cleaned[:limit].rstrip()}..."


def _hit_preview(hit: Dict[str, Any]) -> str:
    for key in ("snippet", "_content", "content", "chunk_text", "text", "summary"):
        value = hit.get(key)
        if value:
            return _safe_preview(str(value))
    return ""


def _top_sources(result: Dict[str, Any], *, limit: int = 3) -> List[Dict[str, str]]:
    rows: List[Dict[str, str]] = []
    for hit in _raw_hits(result)[:limit]:
        rows.append(
            {
                "title": _safe_preview(str(hit.get("title") or hit.get("_title") or hit.get("document_id") or hit.get("id") or "")),
                "source": _safe_preview(str(hit.get("source") or hit.get("_source") or hit.get("url") or "")),
                "snippet": _hit_preview(hit),
            }
        )
    if rows:
        return rows
    for citation in _citations(result)[:limit]:
        rows.append(
            {
                "title": _safe_preview(str(citation.get("title") or citation.get("document_id") or citation.get("id") or "")),
                "source": _safe_preview(str(citation.get("source") or citation.get("url") or "")),
                "snippet": _safe_preview(str(citation.get("snippet") or "")),
            }
        )
    return rows


def _case_bool(case: Dict[str, Any], key: str, default: bool = False) -> bool:
    value = case.get(key, default)
    if isinstance(value, str):
        return value.strip().lower() in {"1", "true", "yes", "y"}
    return bool(value)


def _case_int(case: Dict[str, Any], key: str, default: Optional[int] = None) -> Optional[int]:
    value = case.get(key, default)
    if value is None:
        return None
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def _expects_no_results(case: Dict[str, Any]) -> bool:
    if "expect_no_results" in case:
        return _case_bool(case, "expect_no_results", False)
    expected_citations = _case_int(case, "expected_citation_count")
    return (
        expected_citations == 0
        and not _as_list(case.get("expected_doc_ids"))
        and not _as_list(case.get("must_include"))
    )


def _is_skipped_case(case: Dict[str, Any]) -> bool:
    if _case_bool(case, "skip", False):
        return True
    if "readiness_required" in case and not _case_bool(case, "readiness_required", True):
        return True
    return False


def skipped_comparison(case: Dict[str, Any]) -> Dict[str, Any]:
    reason = str(case.get("skip_reason") or "readiness_not_required")
    return {
        "id": case.get("id"),
        "domain": case.get("domain"),
        "question": case.get("question"),
        "old": {
            "kb_text_size": 0,
            "citation_count": 0,
            "raw_hit_count": 0,
            "recall_at_k": None,
            "must_include_ok": None,
            "must_not_include_ok": None,
        },
        "new": {
            "packed_context_size": 0,
            "citation_count": 0,
            "raw_hit_count": 0,
            "recall_at_k": None,
            "must_include_ok": None,
            "must_not_include_ok": None,
            "cache_hit": None,
            "fallback_used": False,
            "retrieval_latency_ms": None,
        },
        "duplicate_context_reduction": 0,
        "packed_context_reduction": 0,
        "missing_expected_citations": [],
        "ready_signals": {
            "old_default_path_available": True,
            "new_path_available": True,
            "fallback_not_used": True,
            "citation_count_acceptable": True,
            "citation_count_not_worse": True,
            "packed_context_smaller_or_equal": True,
            "no_missing_expected_citations": True,
            "new_no_results_ok": True,
            "old_unexpected_results": False,
        },
        "status": "skipped",
        "reasons": [reason],
        "diagnostics": {
            "case_id": case.get("id"),
            "domain": case.get("domain"),
            "classification": "skipped",
            "skip_reason": reason,
        },
    }


def evaluate_rag_case(
    case: Dict[str, Any],
    result: Dict[str, Any],
    *,
    answer: str = "",
    k: int = 5,
) -> Dict[str, Any]:
    """Evaluate one mocked RAG result against a tiny offline case."""
    hits = _raw_hits(result)
    citations = _citations(result)
    expected_doc_ids = {str(item) for item in _as_list(case.get("expected_doc_ids"))}
    observed_doc_ids = [doc_id for doc_id in (_doc_id(hit) for hit in hits[:k]) if doc_id]
    observed_set = set(observed_doc_ids)
    found_expected = expected_doc_ids & observed_set

    recall_at_k = None
    if expected_doc_ids:
        recall_at_k = len(found_expected) / len(expected_doc_ids)

    expected_citation_count = case.get("expected_citation_count")
    citation_count_ok = None
    if expected_citation_count is not None:
        citation_count_ok = len(citations) >= int(expected_citation_count)

    min_citation_count = _case_int(case, "min_citation_count")
    max_citation_count = _case_int(case, "max_citation_count")
    min_raw_hit_count = _case_int(case, "min_raw_hit_count")
    max_raw_hit_count = _case_int(case, "max_raw_hit_count")

    citation_precision_proxy = None
    if citations:
        complete = 0
        for citation in citations:
            if citation.get("title") or citation.get("source") or citation.get("url"):
                complete += 1
        citation_precision_proxy = complete / len(citations)

    answer_text = answer or result.get("answer") or result.get("packed_context") or result.get("kb_text") or ""
    must_include = [str(item) for item in _as_list(case.get("must_include"))]
    must_not_include = [str(item) for item in _as_list(case.get("must_not_include"))]
    metrics = dict(result.get("metrics") or {})
    cache = dict(result.get("cache") or {})

    return {
        "id": case.get("id"),
        "domain": case.get("domain"),
        "question": case.get("question"),
        "recall_at_k": recall_at_k,
        "expected_doc_ids_found": sorted(found_expected),
        "observed_doc_ids": observed_doc_ids,
        "citation_count": len(citations),
        "citation_count_ok": citation_count_ok,
        "min_citation_count_ok": None if min_citation_count is None else len(citations) >= min_citation_count,
        "max_citation_count_ok": None if max_citation_count is None else len(citations) <= max_citation_count,
        "raw_hit_count": len(hits),
        "min_raw_hit_count_ok": None if min_raw_hit_count is None else len(hits) >= min_raw_hit_count,
        "max_raw_hit_count_ok": None if max_raw_hit_count is None else len(hits) <= max_raw_hit_count,
        "citation_precision_proxy": citation_precision_proxy,
        "must_include_ok": _text_contains_all(answer_text, must_include),
        "must_not_include_ok": not _text_contains_any(answer_text, must_not_include),
        "packed_context_size": len(result.get("packed_context") or result.get("kb_text") or ""),
        "retrieval_latency_ms": metrics.get("retrieval_latency_ms") or metrics.get("latency_ms"),
        "cache_hit": cache.get("hit"),
        "expect_no_results": _expects_no_results(case),
    }


def evaluate_rag_cases(
    cases: Iterable[Dict[str, Any]],
    results_by_id: Dict[str, Dict[str, Any]],
    *,
    answers_by_id: Optional[Dict[str, str]] = None,
    k: int = 5,
) -> List[Dict[str, Any]]:
    answers_by_id = answers_by_id or {}
    evaluations: List[Dict[str, Any]] = []
    for case in cases:
        case_id = str(case.get("id"))
        evaluations.append(
            evaluate_rag_case(
                case,
                results_by_id.get(case_id, {}),
                answer=answers_by_id.get(case_id, ""),
                k=k,
            )
        )
    return evaluations


def compare_brain_rag_outputs(
    case: Dict[str, Any],
    old_result: Dict[str, Any],
    new_result: Dict[str, Any],
    *,
    old_answer: str = "",
    new_answer: str = "",
    k: int = 5,
) -> Dict[str, Any]:
    """Compare old search_agent-style Brain retrieval with new rag_core-style retrieval."""
    if _is_skipped_case(case):
        return skipped_comparison(case)

    old_context = _context_text(old_result, prefer_packed=False)
    new_context = _context_text(new_result, prefer_packed=True)
    old_hits = _raw_hits(old_result)
    new_hits = _raw_hits(new_result)
    old_citations = _citations(old_result)
    new_citations = _citations(new_result)

    old_eval = evaluate_rag_case(case, old_result, answer=old_answer or old_context, k=k)
    new_eval = evaluate_rag_case(case, new_result, answer=new_answer or new_context, k=k)

    old_fingerprints = _fingerprint_blocks(old_context)
    new_fingerprints = _fingerprint_blocks(new_context)
    duplicate_context_reduction = max(0, len(old_fingerprints) - len(set(new_fingerprints)))
    packed_context_reduction = len(old_context) - len(new_context)

    expected_doc_ids = {str(item) for item in _as_list(case.get("expected_doc_ids"))}
    old_citation_keys = {_citation_key(citation) for citation in old_citations}
    new_citation_keys = {_citation_key(citation) for citation in new_citations}
    missing_expected_citations = sorted(expected_doc_ids - (new_citation_keys | set(new_eval["observed_doc_ids"])))

    comparison = {
        "id": case.get("id"),
        "domain": case.get("domain"),
        "question": case.get("question"),
        "old": {
            "kb_text_size": len(old_context),
            "citation_count": len(old_citations),
            "raw_hit_count": len(old_hits),
            "recall_at_k": old_eval.get("recall_at_k"),
            "must_include_ok": old_eval.get("must_include_ok"),
            "must_not_include_ok": old_eval.get("must_not_include_ok"),
        },
        "new": {
            "packed_context_size": len(new_context),
            "citation_count": len(new_citations),
            "raw_hit_count": len(new_hits),
            "recall_at_k": new_eval.get("recall_at_k"),
            "must_include_ok": new_eval.get("must_include_ok"),
            "must_not_include_ok": new_eval.get("must_not_include_ok"),
            "cache_hit": dict(new_result.get("cache") or {}).get("hit"),
            "fallback_used": bool(new_result.get("rag_core_fallback")),
            "retrieval_latency_ms": dict(new_result.get("metrics") or {}).get("retrieval_latency_ms")
            or dict(new_result.get("metrics") or {}).get("latency_ms"),
        },
        "duplicate_context_reduction": duplicate_context_reduction,
        "packed_context_reduction": packed_context_reduction,
        "missing_expected_citations": missing_expected_citations,
    }
    ready = readiness_signals(
        case=case,
        old_result=old_result,
        new_result=new_result,
        comparison=comparison,
        old_eval=old_eval,
        new_eval=new_eval,
    )
    comparison["ready_signals"] = ready["signals"]
    comparison["status"] = ready["status"]
    comparison["reasons"] = ready["reasons"]
    diagnostics = comparison_diagnostics(
        case=case,
        old_result=old_result,
        new_result=new_result,
        old_context=old_context,
        new_context=new_context,
        comparison=comparison,
    )
    if diagnostics:
        comparison["diagnostics"] = diagnostics
    return comparison


def comparison_diagnostics(
    *,
    case: Dict[str, Any],
    old_result: Dict[str, Any],
    new_result: Dict[str, Any],
    old_context: str,
    new_context: str,
    comparison: Dict[str, Any],
) -> Dict[str, Any]:
    reasons = set(comparison.get("reasons") or [])
    if not reasons:
        return {}

    must_include = [str(term) for term in _as_list(case.get("must_include")) if str(term).strip()]
    old_presence = _terms_presence(old_context, must_include)
    new_presence = _terms_presence(new_context, must_include)
    missing = [term for term in must_include if not new_presence.get(term, False)]
    old_citation_count = comparison.get("old", {}).get("citation_count", len(_citations(old_result)))
    new_citation_count = comparison.get("new", {}).get("citation_count", len(_citations(new_result)))
    new_raw_hit_count = comparison.get("new", {}).get("raw_hit_count", len(_raw_hits(new_result)))

    classification = "unknown"
    if "missing_must_include" in reasons:
        if missing and all(not old_presence.get(term, False) for term in missing):
            classification = "fixture_expectation_issue"
        elif missing and any(old_presence.get(term, False) for term in missing):
            classification = "packed_context_drop_issue"
        elif new_raw_hit_count == 0 and new_citation_count == 0:
            classification = "retrieval_relevance_issue"
        else:
            classification = "retrieval_relevance_issue"
    elif "citation_drop" in reasons:
        classification = "acceptable_citation_reduction" if comparison.get("ready_signals", {}).get("citation_count_acceptable") else "risky_citation_loss"
    elif "old_unexpected_results" in reasons:
        classification = "old_path_over_retrieved"
    elif "unexpected_results_for_no_results_case" in reasons:
        classification = "retrieval_relevance_issue"

    return {
        "case_id": case.get("id"),
        "domain": case.get("domain"),
        "missing_must_include_terms": missing,
        "old_citation_count": old_citation_count,
        "new_citation_count": new_citation_count,
        "new_raw_hit_count": new_raw_hit_count,
        "old_term_presence": old_presence,
        "new_term_presence": new_presence,
        "top_sources": _top_sources(new_result),
        "old_preview": _safe_preview(old_context),
        "new_preview": _safe_preview(new_context),
        "classification": classification,
    }


def readiness_signals(
    *,
    case: Optional[Dict[str, Any]] = None,
    old_result: Dict[str, Any],
    new_result: Dict[str, Any],
    comparison: Dict[str, Any],
    old_eval: Optional[Dict[str, Any]] = None,
    new_eval: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    case = case or {}
    old_eval = old_eval or evaluate_rag_case(case, old_result)
    new_eval = new_eval or evaluate_rag_case(case, new_result)
    old_citation_count = comparison.get("old", {}).get("citation_count", len(_citations(old_result)))
    new_citation_count = comparison.get("new", {}).get("citation_count", len(_citations(new_result)))
    old_raw_hit_count = comparison.get("old", {}).get("raw_hit_count", len(_raw_hits(old_result)))
    new_raw_hit_count = comparison.get("new", {}).get("raw_hit_count", len(_raw_hits(new_result)))
    allowed_citation_drop = _case_int(case, "allowed_citation_drop", 0) or 0
    expect_no_results = _expects_no_results(case)
    max_citations_for_no_results = _case_int(case, "max_citation_count", 0) or 0
    max_hits_for_no_results = _case_int(case, "max_raw_hit_count", 0) or 0
    new_no_results_ok = (
        new_citation_count <= max_citations_for_no_results
        and new_raw_hit_count <= max_hits_for_no_results
    )
    old_unexpected_results = (
        old_citation_count > max_citations_for_no_results
        or old_raw_hit_count > max_hits_for_no_results
    )
    citation_count_not_worse = new_citation_count >= old_citation_count
    citation_count_acceptable = new_citation_count >= max(0, old_citation_count - allowed_citation_drop)
    if expect_no_results:
        citation_count_acceptable = new_no_results_ok
        citation_count_not_worse = new_citation_count >= old_citation_count

    signals = {
        "old_default_path_available": isinstance(old_result, dict),
        "new_path_available": isinstance(new_result, dict),
        "fallback_not_used": not bool(new_result.get("rag_core_fallback")),
        "citation_count_acceptable": citation_count_acceptable,
        "citation_count_not_worse": citation_count_not_worse,
        "packed_context_smaller_or_equal": comparison.get("packed_context_reduction", 0) >= 0,
        "no_missing_expected_citations": not comparison.get("missing_expected_citations"),
        "new_no_results_ok": new_no_results_ok if expect_no_results else True,
        "old_unexpected_results": old_unexpected_results if expect_no_results else False,
    }
    reasons: List[str] = []
    fail_reasons: set[str] = set()

    if old_result.get("infrastructure_failed") or new_result.get("infrastructure_failed"):
        reasons.append("infrastructure_failed")
        fail_reasons.add("infrastructure_failed")

    if not signals["fallback_not_used"]:
        reasons.append("fallback_used")

    if _as_list(case.get("must_include")) and not bool(new_eval.get("must_include_ok")):
        reasons.append("missing_must_include")
        fail_reasons.add("missing_must_include")

    if not bool(new_eval.get("must_not_include_ok")):
        reasons.append("must_not_include_found")
        fail_reasons.add("must_not_include_found")

    if expect_no_results:
        if old_unexpected_results:
            reasons.append("old_unexpected_results")
        if not new_no_results_ok:
            reasons.append("unexpected_results_for_no_results_case")
            fail_reasons.add("unexpected_results_for_no_results_case")

    if not signals["citation_count_acceptable"] and not expect_no_results:
        reasons.append("citation_drop")

    min_citations = _case_int(case, "min_citation_count")
    if min_citations is not None and new_citation_count < min_citations:
        reasons.append("citation_count_below_min")
        fail_reasons.add("citation_count_below_min")

    max_citations = _case_int(case, "max_citation_count")
    if max_citations is not None and new_citation_count > max_citations:
        reasons.append("citation_count_above_max")
        if expect_no_results:
            fail_reasons.add("citation_count_above_max")

    min_hits = _case_int(case, "min_raw_hit_count")
    if min_hits is not None and new_raw_hit_count < min_hits:
        reasons.append("raw_hit_count_below_min")
        fail_reasons.add("raw_hit_count_below_min")

    max_hits = _case_int(case, "max_raw_hit_count")
    if max_hits is not None and new_raw_hit_count > max_hits:
        reasons.append("raw_hit_count_above_max")
        if expect_no_results:
            fail_reasons.add("raw_hit_count_above_max")

    if comparison.get("missing_expected_citations"):
        reasons.append("missing_expected_citations")
        fail_reasons.add("missing_expected_citations")

    if fail_reasons:
        status = "fail"
    elif reasons:
        status = "warn"
    else:
        status = "pass"

    deduped_reasons = list(dict.fromkeys(reasons))
    return {"signals": signals, "status": status, "reasons": deduped_reasons}


def summarize_comparisons(comparisons: Iterable[Dict[str, Any]]) -> Dict[str, int]:
    rows = list(comparisons)
    summary = {
        "total": len(rows),
        "passed": 0,
        "warned": 0,
        "failed": 0,
        "skipped": 0,
        "infrastructure_failures": 0,
        "no_results_failures": 0,
        "must_include_failures": 0,
        "citation_warnings_or_failures": 0,
        "old_path_over_retrieved": 0,
    }
    for row in rows:
        status = row.get("status")
        if status == "pass":
            summary["passed"] += 1
        elif status == "warn":
            summary["warned"] += 1
        elif status == "fail":
            summary["failed"] += 1
        elif status == "skipped":
            summary["skipped"] += 1
        reasons = set(row.get("reasons") or [])
        if "infrastructure_failed" in reasons:
            summary["infrastructure_failures"] += 1
        if "unexpected_results_for_no_results_case" in reasons:
            summary["no_results_failures"] += 1
        if "missing_must_include" in reasons:
            summary["must_include_failures"] += 1
        if "citation_drop" in reasons or "citation_count_below_min" in reasons:
            summary["citation_warnings_or_failures"] += 1
        if "old_unexpected_results" in reasons:
            summary["old_path_over_retrieved"] += 1
    return summary


def compare_brain_retrievers(
    case: Dict[str, Any],
    *,
    old_retriever: Callable[..., Dict[str, Any]],
    new_retriever: Callable[..., Dict[str, Any]],
    top_k: int = 10,
) -> Dict[str, Any]:
    question = str(case.get("question") or "")
    domain = str(case.get("domain") or "Tax")

    if _is_skipped_case(case):
        return skipped_comparison(case)

    started = time.perf_counter()
    old_result = old_retriever(user_query=question, domain=domain, top_k=top_k)
    old_latency = round((time.perf_counter() - started) * 1000, 1)
    old_result.setdefault("metrics", {})["retrieval_latency_ms"] = old_latency

    cache: Dict[str, Dict[str, Any]] = {}
    started = time.perf_counter()
    new_result = new_retriever(user_query=question, domain=domain, top_k=top_k, cache=cache)
    new_latency = round((time.perf_counter() - started) * 1000, 1)
    new_result.setdefault("metrics", {})["retrieval_latency_ms"] = new_latency

    # HARD FAILURE CHECK: Raise an error if there is an infrastructure failure (e.g. credential/API key issue)
    if old_result.get("infrastructure_failed") or new_result.get("infrastructure_failed"):
        old_errs = old_result.get("search_errors") or []
        new_errs = new_result.get("search_errors") or []
        combined_errs = list(set(list(old_errs) + list(new_errs)))
        err_msg = "\n".join(f"- {e}" for e in combined_errs)
        raise RuntimeError(
            f"RAG Evaluation aborted due to RAG infrastructure/authentication failure!\n"
            f"Search Errors encountered:\n{err_msg}"
        )

    return compare_brain_rag_outputs(case, old_result, new_result, k=top_k)


def _mock_result_for_case(case: Dict[str, Any], *, packed: bool) -> Dict[str, Any]:
    expected = _as_list(case.get("expected_doc_ids"))
    hits = [{"document_id": doc_id, "_content": " ".join(_as_list(case.get("must_include")))} for doc_id in expected]
    citations = [{"document_id": doc_id, "title": str(doc_id)} for doc_id in expected]
    text = " ".join(_as_list(case.get("must_include")))
    if packed:
        return {
            "kb_text": f"{text}\n\n{text}".strip(),
            "packed_context": text,
            "raw_hits": hits,
            "citations": citations,
            "cache": {"hit": False},
            "metrics": {"retrieval_latency_ms": 0.0},
        }
    return {
        "kb_text": f"{text}\n\n{text}".strip(),
        "results": hits,
        "citations": citations,
        "metrics": {"retrieval_latency_ms": 0.0},
    }


def run_mock_brain_comparison(cases: Iterable[Dict[str, Any]]) -> List[Dict[str, Any]]:
    return [
        compare_brain_rag_outputs(
            case,
            _mock_result_for_case(case, packed=False),
            _mock_result_for_case(case, packed=True),
        )
        for case in cases
    ]


def _default_cases_path() -> Path:
    return Path(__file__).resolve().parents[2] / "tests" / "fixtures" / "rag_eval_cases.json"


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Offline Brain RAG old-vs-new comparison helper.")
    parser.add_argument("--cases", default=str(_default_cases_path()), help="Path to RAG eval cases JSON.")
    parser.add_argument("--compare-brain", action="store_true", help="Run Brain RAG comparison.")
    parser.add_argument("--live", action="store_true", help="Opt in to live Azure Search/OpenAI retrieval.")
    args = parser.parse_args(argv)

    if not args.compare_brain:
        parser.print_help()
        return 0

    cases = load_eval_cases(args.cases)
    if not args.live:
        results = run_mock_brain_comparison(cases)
        print(json.dumps({"summary": summarize_comparisons(results), "results": results}, indent=2, ensure_ascii=False))
        return 0

    from app.tax_velocity.services.search_agent import search_agent
    from app.tax_velocity.services.rag_core import retrieve_context

    results = [
        compare_brain_retrievers(
            case,
            old_retriever=search_agent,
            new_retriever=retrieve_context,
        )
        for case in cases
    ]
    print(json.dumps({"summary": summarize_comparisons(results), "results": results}, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
