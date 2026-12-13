from __future__ import annotations

import hashlib
import logging
import re
from typing import Any, Dict, List, Optional, MutableMapping

from app.tax_velocity.services.rag_types import Citation, RawHit, RetrievalResult
from app.tax_velocity.services.search_agent import search_agent

logger = logging.getLogger(__name__)

DEFAULT_CONTEXT_MAX_CHARS = 12_000
DEFAULT_CITATION_LIMIT = 12
NEAR_DUPLICATE_TOKEN_OVERLAP = 0.95
EXACT_IDENTIFIER_RE = re.compile(r"\b(?=[A-Z0-9-]{8,}\b)(?=[A-Z0-9-]*[A-Z])(?=[A-Z0-9-]*\d)[A-Z0-9]+(?:-[A-Z0-9]+)+\b")


def _stable_key(value: Any) -> str:
    raw = repr(value).encode("utf-8", errors="ignore")
    return hashlib.sha256(raw).hexdigest()


def normalize_query_for_cache(query: str) -> str:
    """Normalize only safe equivalences for request-scoped cache keys."""
    cleaned = re.sub(r"\s+", " ", (query or "").strip().lower())
    return cleaned


def _retrieval_cache_key(
    user_query: str,
    *,
    domain: str,
    domains: Optional[List[str]],
    top_k: int,
    priority: Optional[str],
    include_client_kb: bool,
    legal_priority: bool,
    client_kb_mode: str,
    recency_bias: bool,
) -> str:
    return _stable_key(
        (
            normalize_query_for_cache(user_query),
            domain,
            tuple((entry or "").strip().lower() for entry in (domains or [])),
            top_k,
            priority,
            include_client_kb,
            legal_priority,
            client_kb_mode,
            recency_bias,
        )
    )


def _citation_fingerprint(citation: Citation) -> str:
    chunk = str(
        citation.get("chunk_id")
        or citation.get("chunk_index")
        or citation.get("page")
        or citation.get("page_number")
        or citation.get("document_id")
        or ""
    ).strip().lower()
    url = str(citation.get("url") or "").strip().lower()
    if url:
        return f"url:{url}|chunk:{chunk}" if chunk else f"url:{url}"
    source = str(citation.get("source") or "").strip().lower()
    if source:
        return f"source:{source}|chunk:{chunk}" if chunk else f"source:{source}"
    return "|".join(
        str(citation.get(key) or "").strip().lower()
        for key in ("title", "index")
    )


def _dedupe_citations(citations: List[Citation], *, limit: int = DEFAULT_CITATION_LIMIT) -> List[Citation]:
    deduped: List[Citation] = []
    seen: set[str] = set()
    for citation in citations or []:
        if not isinstance(citation, dict):
            citation = {"source": str(citation)}
        fingerprint = _citation_fingerprint(citation) or str(citation)
        if fingerprint in seen:
            continue
        seen.add(fingerprint)
        deduped.append(dict(citation))
        if len(deduped) >= limit:
            break
    return deduped


def _normalize_raw_hits(result: Dict[str, Any]) -> List[RawHit]:
    raw_hits = result.get("raw_hits") or result.get("results") or []
    if isinstance(raw_hits, list):
        return [dict(hit) for hit in raw_hits if isinstance(hit, dict)]
    return []


def _hits_from_citations(citations: List[Citation]) -> List[RawHit]:
    hits: List[RawHit] = []
    for citation in citations:
        hits.append(
            {
                "title": citation.get("title") or citation.get("source") or "",
                "url": citation.get("url") or citation.get("source") or "",
                "snippet": citation.get("snippet") or "",
                "source": citation.get("source") or "",
                "score": citation.get("score"),
                "_from_citation": True,
            }
        )
    return hits


def _split_context_blocks(kb_text: str) -> List[str]:
    if not kb_text:
        return []
    parts = re.split(r"\n\s*(?:---+|={3,}.*?={3,})\s*\n", kb_text)
    return [part.strip() for part in parts if part and part.strip()]


def _block_fingerprint(text: str) -> str:
    cleaned = re.sub(r"\s+", " ", (text or "").strip().lower())
    return f"{cleaned[:300]}:{len(cleaned)}"


def _tokens(text: str) -> set[str]:
    return {
        token
        for token in re.split(r"[^a-zA-Z0-9]+", (text or "").lower())
        if len(token) > 2
    }


def _near_duplicate(text: str, prior_token_sets: List[set[str]]) -> bool:
    current = _tokens(text)
    if not current:
        return False
    for prior in prior_token_sets:
        if not prior:
            continue
        overlap = len(current & prior) / max(min(len(current), len(prior)), 1)
        if overlap >= NEAR_DUPLICATE_TOKEN_OVERLAP:
            return True
    return False


def _score_value(hit: RawHit) -> float:
    for key in ("score", "_score", "@search.score", "rerank_score"):
        value = hit.get(key)
        if value is None:
            continue
        try:
            return float(value)
        except Exception:
            continue
    return 0.0


def _score_values(raw_hits: List[RawHit]) -> List[float]:
    scores = [_score_value(hit) for hit in raw_hits]
    return [score for score in scores if score]


def _hit_text(hit: RawHit) -> str:
    return str(
        hit.get("_content")
        or hit.get("content")
        or hit.get("chunk_text")
        or hit.get("text")
        or hit.get("snippet")
        or hit.get("summary")
        or ""
    ).strip()


def _extract_exact_identifier(query: str) -> Optional[str]:
    cleaned = (query or "").strip()
    match = EXACT_IDENTIFIER_RE.search(cleaned)
    if match:
        return match.group(0)
    return None


def _result_evidence_text(result: Dict[str, Any]) -> str:
    pieces: List[str] = [
        str(result.get("kb_text") or ""),
        str(result.get("packed_context") or ""),
    ]
    for hit in _normalize_raw_hits(result):
        for key in ("title", "_title", "source", "url", "_content", "content", "chunk_text", "text", "snippet", "summary"):
            value = hit.get(key)
            if value:
                pieces.append(str(value))
    for citation in result.get("citations") or []:
        if not isinstance(citation, dict):
            pieces.append(str(citation))
            continue
        for key in ("title", "source", "url", "document_id", "doc_id", "id", "chunk_id", "snippet"):
            value = citation.get(key)
            if value:
                pieces.append(str(value))
    return "\n".join(pieces)


def _has_exact_identifier_evidence(result: Dict[str, Any], identifier: str) -> bool:
    if not identifier:
        return True
    return identifier.lower() in _result_evidence_text(result).lower()


def _empty_exact_identifier_result(raw: Dict[str, Any], *, identifier: str, cache_key: str) -> Dict[str, Any]:
    errors = list(raw.get("search_errors") or [])
    errors.append(f"Exact identifier '{identifier}' was not present in retrieved evidence.")
    status = "low_confidence_no_exact_match"
    return RetrievalResult(
        kb_text="",
        citations=[],
        raw_hits=[],
        packed_context="",
        metrics={
            **dict(raw.get("metrics") or {}),
            "retrieval_count": 0,
            "citation_count": 0,
            "kb_text_chars": 0,
            "no_results": True,
            "low_confidence_retrieval": True,
            "exact_identifier": identifier,
            "search_status": status,
            "search_errors": errors,
            "infrastructure_failed": bool(raw.get("infrastructure_failed", False)),
        },
        cache={"hit": False, "key": cache_key},
        search_status=status,
        search_errors=errors,
        infrastructure_failed=bool(raw.get("infrastructure_failed", False)),
    ).to_dict()


def _citation_for_hit(hit: RawHit, citations: List[Citation]) -> Citation | None:
    hit_url = str(hit.get("url") or hit.get("_source") or hit.get("source") or "").strip().lower()
    hit_title = str(hit.get("title") or hit.get("_title") or "").strip().lower()
    hit_doc = str(hit.get("document_id") or hit.get("doc_id") or hit.get("id") or "").strip().lower()

    for citation in citations:
        cit_url = str(citation.get("url") or citation.get("source") or "").strip().lower()
        cit_title = str(citation.get("title") or "").strip().lower()
        cit_doc = str(citation.get("document_id") or citation.get("doc_id") or citation.get("id") or "").strip().lower()
        if hit_url and cit_url and hit_url == cit_url:
            return citation
        if hit_doc and cit_doc and hit_doc == cit_doc:
            return citation
        if hit_title and cit_title and hit_title == cit_title:
            return citation
    return None


def _blocks_from_raw_hits(raw_hits: List[RawHit], citations: List[Citation]) -> List[tuple[str, Citation | None]]:
    if not raw_hits:
        return []
    if all(hit.get("_from_citation") for hit in raw_hits):
        return []
    indexed = list(enumerate(raw_hits))
    if any(_score_value(hit) for _, hit in indexed):
        indexed.sort(key=lambda item: (_score_value(item[1]), -item[0]), reverse=True)

    blocks: List[tuple[str, Citation | None]] = []
    for _, hit in indexed:
        text = _hit_text(hit)
        if not text:
            continue
        title = str(hit.get("title") or hit.get("_title") or "").strip()
        block = f"{title}\n{text}".strip() if title and title not in text[:120] else text
        blocks.append((block, _citation_for_hit(hit, citations)))
    return blocks


def pack_context(
    result: Dict[str, Any],
    *,
    max_chars: int = DEFAULT_CONTEXT_MAX_CHARS,
    citation_limit: int = DEFAULT_CITATION_LIMIT,
) -> Dict[str, Any]:
    """Dedupe and cap retrieved context while preserving compatible fields."""
    kb_text = result.get("kb_text") or ""
    raw_citations = result.get("citations") or []
    citations = _dedupe_citations(raw_citations, limit=citation_limit)
    raw_hits = _normalize_raw_hits(result)

    blocks: List[str] = []
    mapped_citations: List[Citation] = []
    seen: set[str] = set()
    prior_token_sets: List[set[str]] = []
    used_chars = 0
    removed_duplicate_blocks = 0
    removed_low_score_blocks = 0
    source_blocks = _blocks_from_raw_hits(raw_hits, citations)
    if not source_blocks:
        source_blocks = [(block, None) for block in _split_context_blocks(kb_text)]

    for block, citation in source_blocks:
        fingerprint = _block_fingerprint(block)
        if fingerprint in seen or _near_duplicate(block, prior_token_sets):
            removed_duplicate_blocks += 1
            continue
        next_chars = len(block) + (2 if blocks else 0)
        if blocks and used_chars + next_chars > max_chars:
            removed_low_score_blocks += 1 + max(0, len(source_blocks) - len(blocks) - removed_duplicate_blocks - removed_low_score_blocks - 1)
            break
        if not blocks and len(block) > max_chars:
            block = block[:max_chars]
            next_chars = len(block)
        seen.add(fingerprint)
        prior_token_sets.append(_tokens(block))
        blocks.append(block)
        if citation:
            mapped_citations.append(citation)
        used_chars += next_chars

    packed_context = "\n\n".join(blocks)[:max_chars]
    packed_citations = _dedupe_citations(mapped_citations or citations, limit=citation_limit)
    scores = _score_values(raw_hits)
    output = dict(result)
    output["citations"] = packed_citations
    output["packed_context"] = packed_context
    output["metrics"] = {
        **dict(result.get("metrics") or {}),
        "packed_chars": len(packed_context),
        "raw_context_size": len(kb_text),
        "packed_context_size": len(packed_context),
        "citation_count": len(packed_citations),
        "deduped_context_blocks": len(blocks),
        "source_context_blocks": len(source_blocks),
        "removed_duplicate_blocks": removed_duplicate_blocks,
        "removed_low_score_blocks": removed_low_score_blocks,
        "retained_citation_count": len(packed_citations),
        "dropped_citation_count": max(0, len(raw_citations) - len(packed_citations)),
        "top_score": max(scores) if scores else None,
        "min_score": min(scores) if scores else None,
        "no_results": not bool(packed_context or citations),
    }
    return output


def retrieve_context(
    user_query: str,
    *,
    domain: str = "General",
    domains: Optional[List[str]] = None,
    top_k: int = 10,
    priority: Optional[str] = None,
    include_client_kb: bool = False,
    legal_priority: bool = False,
    client_kb_mode: str = "auto",
    recency_bias: bool = True,
    cache: Optional[MutableMapping[str, Dict[str, Any]]] = None,
    max_context_chars: int = DEFAULT_CONTEXT_MAX_CHARS,
) -> Dict[str, Any]:
    """Retrieve context through search_agent and normalize the result contract."""
    cache_key = _retrieval_cache_key(
        user_query,
        domain=domain,
        domains=domains,
        top_k=top_k,
        priority=priority,
        include_client_kb=include_client_kb,
        legal_priority=legal_priority,
        client_kb_mode=client_kb_mode,
        recency_bias=recency_bias,
    )
    cache_key = _stable_key((cache_key, max_context_chars))
    if cache is not None and cache_key in cache:
        cached = dict(cache[cache_key])
        cached["cache"] = {**dict(cached.get("cache") or {}), "hit": True, "key": cache_key}
        return cached

    try:
        raw = search_agent(
            user_query=user_query,
            domain=domain,
            domains=domains,
            top_k=top_k,
            priority=priority,
            include_client_kb=include_client_kb,
            legal_priority=legal_priority,
            client_kb_mode=client_kb_mode,
            recency_bias=recency_bias,
        )
    except Exception as e:
        logger.exception("RAG retrieval failed")
        raw = {
            "kb_text": "",
            "citations": [],
            "search_status": "failed",
            "search_errors": [f"RAG retrieval failed with unexpected exception: {e}"],
            "infrastructure_failed": True,
        }

    exact_identifier = _extract_exact_identifier(user_query)
    if exact_identifier and not raw.get("infrastructure_failed") and not _has_exact_identifier_evidence(raw, exact_identifier):
        normalized = _empty_exact_identifier_result(raw, identifier=exact_identifier, cache_key=cache_key)
        if cache is not None:
            cache[cache_key] = dict(normalized)
        return normalized

    kb_text = raw.get("kb_text") or ""
    citations = _dedupe_citations(raw.get("citations") or [], limit=max(DEFAULT_CITATION_LIMIT, top_k))
    raw_hits = _normalize_raw_hits(raw)
    if not raw_hits and citations:
        raw_hits = _hits_from_citations(citations)

    search_status = raw.get("search_status", "success")
    search_errors = raw.get("search_errors", [])
    infrastructure_failed = raw.get("infrastructure_failed", False)

    normalized = RetrievalResult(
        kb_text=kb_text,
        citations=citations,
        raw_hits=raw_hits,
        packed_context="",
        metrics={
            "retrieval_count": len(raw_hits),
            "citation_count": len(citations),
            "kb_text_chars": len(kb_text),
            "no_results": not bool(kb_text or citations or raw_hits),
            "search_status": search_status,
            "search_errors": search_errors,
            "infrastructure_failed": infrastructure_failed,
        },
        cache={"hit": False, "key": cache_key},
        search_status=search_status,
        search_errors=search_errors,
        infrastructure_failed=infrastructure_failed,
    ).to_dict()
    normalized = pack_context(normalized, max_chars=max_context_chars)
    normalized["raw_hits"] = raw_hits
    normalized["kb_text"] = kb_text

    if cache is not None:
        cache[cache_key] = dict(normalized)

    return normalized
