from __future__ import annotations

import os
import logging
import re
import time
from pathlib import Path
from functools import lru_cache
from typing import Any, Dict, List, Optional
from datetime import datetime, timezone

from azure.core.credentials import AzureKeyCredential
from azure.search.documents import SearchClient

try:
    from azure.search.documents.models import VectorizedQuery  # type: ignore
except Exception:  # pragma: no cover - older SDK
    VectorizedQuery = None  # type: ignore

from app.core.llm_client import chat, embed
from app.tax_velocity.services.reranker import rerank_with_llm
from app.core.config import settings
from openpyxl import load_workbook
deployment = settings.BASE_MODEL      # or settings.router_deployment

logger = logging.getLogger(__name__)

# Refactored to dynamically read from settings from app.core.config
def _get_search_endpoint() -> str:
    return str(settings.AZ_SEARCH_ENDPOINT) if settings.AZ_SEARCH_ENDPOINT else ""

def _get_search_api_key() -> str:
    return settings.AZ_SEARCH_API_KEY or ""

def _get_index_default() -> str:
    return settings.AZ_SEARCH_INDEX or ""

def _get_index_tax() -> str:
    return settings.AZ_SEARCH_INDEX_TAX or ""

def _get_index_trade() -> str:
    return settings.AZ_SEARCH_INDEX_TRADE or ""

def _get_index_esg() -> str:
    return settings.AZ_SEARCH_INDEX_ESG or ""

def _get_index_pmo() -> str:
    return settings.AZ_SEARCH_INDEX_PMO or ""

def _get_index_general() -> str:
    return settings.AZ_SEARCH_INDEX_GENERAL or ""

def _get_index_regulatory() -> str:
    return settings.AZ_SEARCH_INDEX_REGULATORYLAW or settings.AZ_SEARCH_INDEX or "your-search-index"

def _get_knowledge_hub_index() -> str:
    return settings.AZ_SEARCH_INDEX_KNOWLEDGE_HUB or "knowledge_hub"

def _get_vector_field() -> str:
    return settings.AZ_SEARCH_VECTOR_FIELD or "contentVector"

CLIENT_KB_DIR = Path(__file__).resolve().parents[2] / "kb"
CLIENT_KB_MAX_ROWS = int(os.getenv("CLIENT_KB_MAX_ROWS", "200"))
CLIENT_KB_MAX_CHARS = int(os.getenv("CLIENT_KB_MAX_CHARS", "12000"))

REWRITE_SYSTEM = """You are a domain-agnostic query rewriter.
Rewrite the user's question into one compact search string for Azure AI Search.
Emphasise: entities, people, projects, regulations/standards, countries/regions, and domain keywords (tax, trade, ESG, PMO, general ops).
Return ONLY the rewritten query string; no commentary."""

COMPRESS_SYSTEM = """You are a concise compressor for retrieved snippets.
Merge overlapping content, remove duplicates/boilerplate, and keep only material facts, rules, definitions, data points, and dates.
Return a single plain text block (<= 8000 chars). Do not invent content."""

CLIENT_HINTS = {"client", "clients", "klant", "klanten", "portfolio", "account", "engagement"}
LEGAL_STATUTE_HINTS = {"statute", "code", "act", "law", "legislation"}
LEGAL_REG_HINTS = {"regulation", "directive", "implementing", "delegated", "ordinance"}
LEGAL_CASE_HINTS = {"case law", "case-law", "case", "court", "judgment", "ruling", "ecli"}
LEGAL_GUIDANCE_HINTS = {"guidance", "policy", "manual", "notice", "circular", "faq", "interpretation"}
LEGAL_SECONDARY_HINTS = {"commentary", "analysis", "newsletter", "blog", "whitepaper", "article"}
KNOWLEDGE_HUB_INTENT_HINTS = (
    "uploaded document",
    "uploaded memo",
    "uploaded file",
    "uploaded report",
    "the document i uploaded",
    "the file i uploaded",
    "the memo i uploaded",
    "my uploaded document",
    "my uploaded file",
    "my uploaded memo",
    "the uploaded",
)
KNOWLEDGE_HUB_SOFT_HINTS = {"memo", "document", "file"}

_CACHE_TTL_SECONDS = 45
_EMBED_CACHE: dict[str, tuple[float, list[float]]] = {}
_SEARCH_CACHE: dict[tuple, tuple[float, Dict[str, Any]]] = {}
_RERANK_MIN_HITS = 6
_RERANK_QUERY_MIN_WORDS = 6
_RERANK_MAX_DOCS = 8


def _cache_get(cache: dict, key):
    entry = cache.get(key)
    if not entry:
        return None
    ts, value = entry
    if time.time() - ts > _CACHE_TTL_SECONDS:
        cache.pop(key, None)
        return None
    return value


def _cache_set(cache: dict, key, value) -> None:
    cache[key] = (time.time(), value)
    if len(cache) > 256:
        cache.pop(next(iter(cache)))


def _select_index(domain: str) -> str:
    domain_normalized = (domain or "").strip().lower()
    idx_regulatory = _get_index_regulatory()
    idx_default = _get_index_default()
    idx_tax = _get_index_tax()
    idx_trade = _get_index_trade()
    idx_esg = _get_index_esg()
    idx_pmo = _get_index_pmo()
    idx_general = _get_index_general()

    if domain_normalized in {"your-search-index", "regulatory_law", "regulatory-law"}:
        return idx_regulatory or idx_default or idx_tax or idx_general
    if domain_normalized == "bis":
        return idx_default or idx_tax or idx_trade or idx_esg or idx_general
    if domain_normalized == "tax" and idx_tax:
        return idx_tax
    if domain_normalized == "trade" and idx_trade:
        return idx_trade
    if domain_normalized == "esg" and idx_esg:
        return idx_esg
    if domain_normalized == "pmo" and idx_pmo:
        return idx_pmo
    if domain_normalized == "general" and idx_general:
        return idx_general
    return idx_default or idx_general or idx_tax or idx_trade or idx_esg or idx_pmo


def _get_knowledge_hub_indexes(domain: str = None) -> List[str]:
    """
    Get Knowledge Hub index (always included for user-uploaded documents).
    Optionally filter by domain if specified.
    
    Args:
        domain: Optional domain filter
        
    Returns:
        List of index names to search (Knowledge Hub only, optionally filtered by domain)
    """
    return [_get_knowledge_hub_index()]


def _has_knowledge_hub_intent(query: str) -> bool:
    """Detect questions that are asking about user-uploaded Knowledge Hub evidence."""
    cleaned = re.sub(r"\s+", " ", (query or "").strip().lower())
    if not cleaned:
        return False
    if any(hint in cleaned for hint in KNOWLEDGE_HUB_INTENT_HINTS):
        return True
    tokens = set(re.split(r"[^a-z0-9]+", cleaned))
    return "uploaded" in tokens and bool(tokens & KNOWLEDGE_HUB_SOFT_HINTS)


def _source_type_for_index(index_name: str) -> str:
    if index_name == _get_knowledge_hub_index():
        return "knowledge_hub"
    if index_name == "local_client_kb":
        return "client_kb"
    return "azure_search"


@lru_cache(maxsize=16)
def _client_for_cached(endpoint: str, api_key: str, index_name: str) -> SearchClient:
    return SearchClient(endpoint, index_name, AzureKeyCredential(api_key))


def _client_for(index_name: str) -> Optional[SearchClient]:
    endpoint = _get_search_endpoint()
    api_key = _get_search_api_key()
    if not (endpoint and api_key and index_name):
        return None
    return _client_for_cached(endpoint, api_key, index_name)


@lru_cache(maxsize=256)
def _rewrite_query(query: str) -> str:
    try:
        result = chat(
            REWRITE_SYSTEM,
            query,
            model=deployment,
            temperature=0.0,
            max_tokens=120,
        )
        return (result or "").strip()[:500] or query
    except Exception:
        return query


def _get_embedding_cached(query: str) -> Optional[list[float]]:
    cached = _cache_get(_EMBED_CACHE, query)
    if cached is not None:
        return cached
    try:
        vector = embed(query)
    except Exception:
        return None
    _cache_set(_EMBED_CACHE, query, vector)
    return vector


def _compress_if_needed(merged: str, *, max_chars: int) -> str:
    if not merged:
        return ""
    if len(merged) <= 1600:
        return merged[:max_chars]
    try:
        kb_text = chat(
            COMPRESS_SYSTEM,
            merged,
            model=deployment,
            temperature=0.0,
            max_tokens=1300,
        )
        return (kb_text or "").strip()[:max_chars]
    except Exception:
        return merged[:max_chars]


# URL pattern to find links in content
_URL_PATTERN = re.compile(
    r'https?://[^\s<>"\')\]]+',
    re.IGNORECASE
)

# Cache for AI-generated titles to avoid repeated LLM calls
_TITLE_CACHE: Dict[str, str] = {}

TITLE_SYSTEM = """Generate a short, descriptive title (max 10 words) for this legal/regulatory document excerpt.
The title should describe what the document is about (e.g., "Tax Treaty Article on Permanent Establishment", "Double Taxation Agreement - Residency Rules").
Return ONLY the title, no quotes or explanation."""


def _extract_url_from_content(content: str, doc_id: str = "") -> Optional[str]:
    """Extract the first valid URL from document content, or construct one for known document types."""
    # First, try to construct URL from known document ID patterns
    if doc_id:
        clean_id = doc_id.replace(".txt", "").replace(".pdf", "").replace(".docx", "")
        
        # Dutch Tractatenblad (BWBV) - link to wetten.overheid.nl
        if clean_id.startswith("BWBV"):
            return f"https://wetten.overheid.nl/{clean_id}"
        
        # German Bundesgesetzblatt (BGBl) 
        if clean_id.startswith("BGBl"):
            return f"https://www.bgbl.de/xaver/bgbl/start.xav?docid={clean_id}"
        
        # EU regulations (CELEX numbers)
        if clean_id.startswith("3") and len(clean_id) >= 10:
            return f"https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=CELEX:{clean_id}"
    
    # Try to find URL in content
    if not content:
        return None
    
    matches = _URL_PATTERN.findall(content)
    for url in matches:
        # Skip blob storage URLs (user can't access)
        if any(skip in url.lower() for skip in ['blob.fabric', 'blob.core', 'onelake', 'azure.blob']):
            continue
        # Clean up trailing punctuation
        url = url.rstrip('.,;:')
        return url
    
    return None


def _generate_ai_title(content: str, doc_id: str) -> str:
    """Generate a descriptive title using AI based on content."""
    if not content or len(content) < 50:
        return doc_id
    
    # Check cache first
    cache_key = content[:500]  # Use first 500 chars as cache key
    if cache_key in _TITLE_CACHE:
        return _TITLE_CACHE[cache_key]
    
    try:
        # Use first 1000 chars for title generation
        snippet = content[:1000]
        title = chat(
            TITLE_SYSTEM,
            snippet,
            model=deployment,
            temperature=0.0,
            max_tokens=30,
        )
        title = (title or "").strip().strip('"\'')[:100]
        if title and len(title) > 10:
            _TITLE_CACHE[cache_key] = title
            # Limit cache size
            if len(_TITLE_CACHE) > 500:
                # Remove oldest entries
                keys_to_remove = list(_TITLE_CACHE.keys())[:100]
                for k in keys_to_remove:
                    _TITLE_CACHE.pop(k, None)
            return title
    except Exception as e:
        logger.debug(f"AI title generation failed: {e}")
    
    return doc_id
def _extract_date_value(hit: Dict[str, Any]) -> Optional[datetime]:
    candidates = [
        "published_date",
        "effective_date",
        "updated_at",
        "created_at",
        "date",
        "timestamp",
        "year",
    ]
    metadata = hit.get("metadata") if isinstance(hit.get("metadata"), dict) else {}

    for key in candidates:
        value = hit.get(key) or metadata.get(key)
        if not value:
            continue
        if isinstance(value, (int, float)) and value > 10_000:
            try:
                return datetime.fromtimestamp(float(value), tz=timezone.utc)
            except Exception:
                continue
        if isinstance(value, str):
            raw = value.strip()
            for fmt in ("%Y-%m-%d", "%Y/%m/%d", "%d-%m-%Y", "%d/%m/%Y"):
                try:
                    return datetime.strptime(raw[:10], fmt).replace(tzinfo=timezone.utc)
                except Exception:
                    continue
            try:
                return datetime.fromisoformat(raw.replace("Z", "+00:00"))
            except Exception:
                continue
        if isinstance(value, datetime):
            return value if value.tzinfo else value.replace(tzinfo=timezone.utc)
    return None
def _search_hybrid(
    index_name: str,
    query: str,
    *,
    top_k: int,
    semantic_config: Optional[str] = None,
    vector: Optional[list[float]] = None,
    errors_list: Optional[List[str]] = None,
) -> List[Dict[str, Any]]:
    # NOTE:
    # We explicitly run Azure AI Search in *hybrid* mode:
    #   - vector_queries carries the dense embedding similarity (via VectorizedQuery)
    #   - search_text + query_type="semantic" turns on the semantic ranker for lexical / concept recall
    # This mirrors the “semantic hybrid” guidance from Azure Search docs and is why we keep semantic_config.
    client = _client_for(index_name)
    vector_field = _get_vector_field()
    if not client:
        if errors_list is not None:
            errors_list.append(f"Azure Search client could not be initialized for index '{index_name}' (missing endpoint or API key).")
        return []

    if semantic_config is None:
        semantic_config = settings.AZ_SEARCH_SEMANTIC_CONFIG or "your-semantic-config"

    vector_queries = None
    if VectorizedQuery and isinstance(vector, list) and len(vector) >= 128:
        vector_queries = [
            VectorizedQuery(
                vector=vector,
                k_nearest_neighbors=top_k,
                fields=vector_field,
            )
        ]

    # Knowledge Hub now has semantic config, so use full hybrid search like other indexes
    fallback_errors: List[str] = []
    try:
        results = client.search(
            search_text=query,
            vector_queries=vector_queries,
            include_total_count=False,
            top=top_k,
            # We only need hybrid (lexical + vector). Semantic ranker is now available.
            query_type="semantic",
            semantic_configuration_name=semantic_config or None,
        )
    except Exception as e:
        logger.warning(
            "Semantic search failed for index %s: %s, retrying without semantic config",
            index_name,
            e,
        )
        fallback_errors.append(f"Semantic search failed for index '{index_name}': {e}")
        # Fallback: try without semantic config
        try:
            results = client.search(
                search_text=query,
                vector_queries=vector_queries,
                include_total_count=False,
                top=top_k,
            )
        except Exception as e2:
            logger.warning(
                "Hybrid search failed for index %s: %s, retrying text-only",
                index_name,
                e2,
            )
            fallback_errors.append(f"Hybrid search fallback failed for index '{index_name}': {e2}")
            try:
                results = client.search(
                    search_text=query,
                    include_total_count=False,
                    top=top_k,
                )
            except Exception as e3:
                logger.warning("Text search failed for index %s: %s", index_name, e3)
                if errors_list is not None:
                    errors_list.extend(fallback_errors)
                    errors_list.append(f"Text-only search fallback failed for index '{index_name}': {e3}")
                return []

    hits: List[Dict[str, Any]] = []
    for document in results:
        data = dict(document)
        data["_score"] = data.get("@search.score")
        content = (
            data.get("content")
            or data.get("text")
            or data.get("chunk")
            or data.get("chunk_text")
            or data.get("page_content")
            or ""
        )
        data["_content"] = content

        metadata = data.get("metadata") or data.get("meta_json_string") or {}
        source = metadata.get("source") if isinstance(metadata, dict) else ""

        # Get document ID for URL construction
        doc_id = data.get("title") or data.get("id") or ""
        
        # Use url or filepath field first (they have full https:// URLs)
        raw_url = (data.get("url") or data.get("filepath") or source or "")[:512]
        
        # Ensure URL has proper protocol prefix for blob/fabric domains
        if raw_url and not raw_url.startswith(("http://", "https://", "/api")):
            if any(domain in raw_url.lower() for domain in ["blob.", "fabric.", "azure.", "microsoft."]):
                raw_url = f"https://{raw_url}"
            elif "." in raw_url and " " not in raw_url:
                raw_url = f"https://{raw_url}"
        
        # Check if there's a better URL - from content or constructed from doc ID
        content_url = _extract_url_from_content(content, doc_id)
        if content_url:
            # Prefer content/constructed URL over blob storage URL (user can access it)
            data["_source"] = content_url
        elif raw_url and not any(skip in raw_url.lower() for skip in ['blob.fabric', 'blob.core', 'onelake']):
            # Use raw_url only if it's not a blob storage URL
            data["_source"] = raw_url
        else:
            # No accessible URL available
            data["_source"] = ""
        
        # Extract title from multiple potential sources
        # For regulatory docs, the "title" field often contains filename, not actual title
        explicit_title = ""
        
        # First try actual title fields (not filename-based)
        for field in ["document_title", "heading", "name"]:
            val = data.get(field)
            if val and not val.endswith((".txt", ".pdf", ".docx")):
                explicit_title = val
                break
        
        # Check metadata for title
        if not explicit_title and isinstance(metadata, dict):
            meta_title = metadata.get("title") or metadata.get("heading") or ""
            if meta_title and not meta_title.endswith((".txt", ".pdf", ".docx")):
                explicit_title = meta_title
        
        # If still no title, use AI to generate one from content
        if not explicit_title and content:
            doc_id = data.get("title") or data.get("id") or "Document"
            if doc_id.endswith((".txt", ".pdf", ".docx")):
                doc_id = doc_id.rsplit(".", 1)[0]
            explicit_title = _generate_ai_title(content, doc_id)
        
        # Final fallback: use the title field but clean it up (remove extension)
        if not explicit_title:
            raw_title = data.get("title") or data.get("id") or "Document"
            # Remove file extension for cleaner display
            if raw_title.endswith((".txt", ".pdf", ".docx")):
                raw_title = raw_title.rsplit(".", 1)[0]
            explicit_title = raw_title
            
        data["_title"] = explicit_title[:160]
        hits.append(data)

    return hits


def _unique_texts(texts: List[str], *, limit: int = 8) -> List[str]:
    output: List[str] = []
    seen: set[str] = set()

    for text in texts:
        cleaned = (text or "").strip()
        if not cleaned:
            continue

        fingerprint = cleaned[:200] + str(len(cleaned))
        if fingerprint in seen:
            continue
        seen.add(fingerprint)
        output.append(cleaned)

        if len(output) >= limit:
            break

    return output


def _normalize_tokens(query: str) -> List[str]:
    tokens = re.split(r"[^a-zA-Z0-9]+", (query or "").lower())
    return [t for t in tokens if len(t) > 2 and t not in CLIENT_HINTS]


def _choose_embedding_query(user_query: str, rewritten: str) -> str:
    if not rewritten:
        return user_query
    if len(rewritten.split()) < 3:
        return user_query
    orig_tokens = set(_normalize_tokens(user_query))
    rewrite_tokens = set(_normalize_tokens(rewritten))
    if orig_tokens and not rewrite_tokens:
        return user_query
    if orig_tokens:
        overlap = len(orig_tokens & rewrite_tokens) / max(len(orig_tokens), 1)
        if overlap < 0.4:
            return user_query
    return rewritten


def _should_rewrite_query(query: str) -> bool:
    cleaned = (query or "").strip()
    if not cleaned:
        return False
    words = cleaned.split()
    if len(words) <= 3 and len(cleaned) <= 48:
        return False
    if len(cleaned) <= 24 and not cleaned.endswith("?"):
        return False
    return True


def _is_infrastructure_search_error(error: str) -> bool:
    err_lower = (error or "").lower()
    phrases = [
        "api key",
        "unauthorized",
        "credential",
        "401",
        "403",
        "forbidden",
        "access denied",
        "doesn't match service's internal",
        "unable to connect",
        "failed to establish a new connection",
        "connection refused",
        "actively refused",
        "proxy",
        "name resolution",
        "temporarily unavailable",
        "service unavailable",
    ]
    return any(phrase in err_lower for phrase in phrases)


def _maybe_rerank_hits(query: str, hits: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    if not hits or len(hits) < _RERANK_MIN_HITS:
        return hits
    if len((query or "").split()) < _RERANK_QUERY_MIN_WORDS:
        return hits
    subset = hits[:_RERANK_MAX_DOCS]
    reranked = rerank_with_llm(query, subset)
    if not reranked or reranked == subset:
        return hits
    return reranked + hits[_RERANK_MAX_DOCS:]


@lru_cache(maxsize=1)
def _load_client_kb_rows() -> List[Dict[str, str]]:
    rows: List[Dict[str, str]] = []
    if not CLIENT_KB_DIR.exists():
        return rows

    for path in CLIENT_KB_DIR.glob("*.xlsx"):
        try:
            wb = load_workbook(path, data_only=True, read_only=True)
        except Exception:
            continue

        try:
            ws = wb.active
            header_cells = next(ws.iter_rows(min_row=1, max_row=1, values_only=True), [])
            headers = [
                str(cell).strip() if cell is not None and str(cell).strip() else f"Column {idx + 1}"
                for idx, cell in enumerate(header_cells)
            ]

            for row in ws.iter_rows(min_row=2, values_only=True):
                if not row or not any(cell is not None and str(cell).strip() for cell in row):
                    continue

                values = []
                for idx, cell in enumerate(row):
                    if cell is None:
                        continue
                    cell_text = str(cell).strip()
                    if not cell_text:
                        continue
                    header = headers[idx] if idx < len(headers) else f"Column {idx + 1}"
                    values.append(f"{header}: {cell_text}")

                if not values:
                    continue

                row_text = " | ".join(values)
                raw_text = " ".join(values)
                title = _pick_client_title(headers, row)

                rows.append(
                    {
                        "title": title,
                        "text": row_text,
                        "raw": raw_text,
                        "source": str(path),
                    }
                )
        finally:
            wb.close()

    return rows


def _pick_client_title(headers: List[str], row: tuple) -> str:
    candidates = {"client", "klant", "name", "naam"}
    for idx, header in enumerate(headers):
        if any(token in header.lower() for token in candidates):
            if idx < len(row) and row[idx] is not None:
                return str(row[idx]).strip() or "Client Entry"

    for cell in row:
        if cell is not None and str(cell).strip():
            return str(cell).strip()

    return "Client Entry"


def _search_client_kb_excel(
    query: str,
    *,
    top_k: int = 5,
    include_all: bool = False,
    max_rows: Optional[int] = None,
    max_chars: Optional[int] = None,
) -> Dict[str, Any]:
    if max_rows is None:
        max_rows = getattr(settings, "CLIENT_KB_MAX_ROWS", 200)
    if max_chars is None:
        max_chars = getattr(settings, "CLIENT_KB_MAX_CHARS", 12000)
    if not query or not query.strip():
        return {"kb_text": "", "citations": []}

    rows = _load_client_kb_rows()
    if not rows:
        return {"kb_text": "", "citations": []}

    query_lower = query.lower()
    tokens = _normalize_tokens(query_lower)
    scored: List[tuple[int, Dict[str, str]]] = []

    for row in rows:
        haystack = row.get("raw", "").lower()
        if not haystack:
            continue
        score = 0
        for token in tokens:
            if token in haystack:
                score += 3
        if query_lower in haystack:
            score += 5
        if score > 0:
            scored.append((score, row))

    if not scored:
        return {"kb_text": "", "citations": []}

    scored.sort(reverse=True, key=lambda item: item[0])
    if include_all:
        top_rows = [row for _, row in scored[: max_rows or len(scored)]]
    else:
        top_rows = [row for _, row in scored[:top_k]]

    citations: List[Dict[str, str]] = []
    contents: List[str] = []
    for row in top_rows:
        title = row.get("title") or "Client Entry"
        source_url = row.get("url") or row.get("source", "")
        text_content = row.get("text", "")
        # Create snippet from text
        snippet = text_content[:150] + "..." if len(text_content) > 150 else text_content
        
        citations.append(
            {
                "title": title,
                "source": row.get("source", ""),
                "url": source_url,
                "index": "local_client_kb",
                "file_type": "xlsx",
                "category": "clients",
                "snippet": snippet,
            }
        )
        contents.append(f"## {title}\n{text_content}")

    kb_text = "\n\n---\n\n".join(contents)
    return {"kb_text": kb_text[:max_chars], "citations": citations[: max_rows or len(citations)]}


def _merge_ordered_results(
    ordered_sources: List[tuple[str, Dict[str, Any]]],
    *,
    kb_text_limit: int = 15000,
    citations_limit: int = 12,
    legal_priority: bool = False,
) -> Dict[str, Any]:
    texts: List[str] = []
    all_citations: List[Dict[str, Any]] = []
    seen_titles: set[str] = set()
    insertion_order = 0

    for label, results in ordered_sources:
        kb_text = (results or {}).get("kb_text") or ""
        if kb_text:
            texts.append(f"=== {label} ===\n{kb_text}")

        for citation in (results or {}).get("citations", []):
            title = citation.get("title", "")
            if title in seen_titles:
                continue
            seen_titles.add(title)
            citation["_order"] = insertion_order
            insertion_order += 1
            all_citations.append(citation)

    if legal_priority and all_citations:
        all_citations.sort(
            key=lambda item: (
                item.get("legal_rank", 99),
                item.get("_order", 0),
            )
        )
    for citation in all_citations:
        citation.pop("_order", None)

    return {
        "kb_text": "\n\n".join(texts)[:kb_text_limit],
        "citations": all_citations[:citations_limit],
    }


def _classify_legal_type(text: str) -> tuple[str, int]:
    cleaned = (text or "").lower()
    if any(token in cleaned for token in LEGAL_STATUTE_HINTS):
        return "statute", 1
    if any(token in cleaned for token in LEGAL_REG_HINTS):
        return "regulation", 2
    if any(token in cleaned for token in LEGAL_CASE_HINTS):
        return "case law", 3
    if any(token in cleaned for token in LEGAL_GUIDANCE_HINTS):
        return "guidance", 4
    if any(token in cleaned for token in LEGAL_SECONDARY_HINTS):
        return "secondary commentary", 5
    return "other", 99


def _annotate_citation(citation: Dict[str, Any]) -> Dict[str, Any]:
    title = citation.get("title", "")
    source = citation.get("source", "")
    index = citation.get("index", "")
    combined = " ".join([title, source, index])
    legal_type, rank = _classify_legal_type(combined)
    citation["legal_type"] = legal_type
    citation["legal_rank"] = rank
    return citation


def search_agent(
    user_query: str,
    *,
    domain: str = "Tax",
    domains: Optional[List[str]] = None,
    top_k: int = 10,
    priority: Optional[str] = None,
    include_client_kb: bool = False,
    legal_priority: bool = False,
    client_kb_mode: str = "auto",
    recency_bias: bool = True,
) -> Dict[str, Any]:
    """
    Search Knowledge Hub and domain-specific Azure Search indexes, then merge results.
    
    Priority order (highest to lowest):
    1. Knowledge Hub (user-uploaded documents)
    2. Tax-specific and tax-adjacent indexes
    
    Args:
        user_query: The search query
        domain: Primary tax workstream filter
        domains: Optional list of tax workstreams to search in Azure
        top_k: Number of results to return
        priority: Optional merge priority ("regulatory" prioritizes Azure indexes)
        include_client_kb: Whether to search local client Excel KB in backend/kb
        client_kb_mode: "auto" (top-k) or "full" (scan + include matches up to caps)
        recency_bias: Prefer most recent records when date metadata is available
        
    Returns:
        Dictionary with kb_text and citations from all sources
    """
    if not user_query:
        return {"kb_text": "", "citations": []}

    cache_key = (
        user_query,
        domain,
        tuple(domains or []),
        top_k,
        priority,
        include_client_kb,
        legal_priority,
        client_kb_mode,
        recency_bias,
    )
    cached = _cache_get(_SEARCH_CACHE, cache_key)
    if cached is not None:
        logger.info("SEARCH CACHE hit")
        return cached

    rewritten = _rewrite_query(user_query) if _should_rewrite_query(user_query) else user_query
    vector_query = _choose_embedding_query(user_query, rewritten)
    vector = _get_embedding_cached(vector_query)
    knowledge_hub_intent = _has_knowledge_hub_intent(user_query)

    # Local client KB (Excel) only when explicitly requested by intent
    local_results = {"kb_text": "", "citations": []}
    if include_client_kb:
        include_all = client_kb_mode == "full"
        client_kb_top_k = max(top_k, 25)
        local_results = _search_client_kb_excel(
            user_query,
            top_k=client_kb_top_k,
            include_all=include_all,
        )
        local_results["citations"] = [_annotate_citation(cit) for cit in local_results.get("citations", [])]

    search_errors: List[str] = []
    infrastructure_failed = False

    # STEP 2: Search Knowledge Hub (user-uploaded documents) - HIGH PRIORITY
    knowledge_hub_results = {"kb_text": "", "citations": []}
    try:
        logger.info("STEP 2: Searching KNOWLEDGE HUB (user-uploaded documents)")
        kb_index = _get_knowledge_hub_index()
        kb_hits = _search_hybrid(kb_index, user_query, top_k=top_k, vector=vector, errors_list=search_errors)
        kb_hits = _maybe_rerank_hits(user_query, kb_hits)

        if kb_hits:
            kb_contents = [hit.get("_content", "") for hit in kb_hits if hit.get("_content")]
            kb_citations: List[Dict[str, str]] = []
            for hit in kb_hits[:top_k]:
                source_url = hit.get("_source") or hit.get("url") or ""
                content_text = hit.get("_content", "")
                filename = (
                    hit.get("original_filename")
                    or hit.get("filename")
                    or hit.get("file_name")
                    or ""
                )
                title = filename or hit.get("_title") or hit.get("title") or "Uploaded Document"
                source = filename or hit.get("_source") or "Knowledge Hub"
                # Create a snippet from the content
                snippet = ""
                if content_text:
                    lines = content_text.strip().split("\n")
                    remaining = " ".join(line.strip() for line in lines[1:] if line.strip())[:200]
                    if not remaining:
                        remaining = " ".join(line.strip() for line in lines if line.strip())[:200]
                    snippet = remaining[:150] + "..." if len(remaining) > 150 else remaining
                    
                kb_citations.append(
                    _annotate_citation(
                        {
                            "title": title,
                            "source": source,
                            "url": source_url,
                            "index": kb_index,
                            "snippet": snippet,
                            "document_id": hit.get("document_id") or hit.get("doc_id") or hit.get("id"),
                            "chunk_id": hit.get("chunk_id") or hit.get("id"),
                            "chunk_index": hit.get("chunk_index"),
                            "source_type": "knowledge_hub",
                            "sourceType": "knowledge_hub",
                            "verified": True,
                            "is_verified": True,
                        }
                    )
                )

            merged = "\n\n".join(_unique_texts(kb_contents, limit=8))[:20000]
            if merged:
                kb_text = _compress_if_needed(merged, max_chars=8000)
                knowledge_hub_results = {
                    "kb_text": kb_text,
                    "citations": kb_citations[:8],
                }
                logger.info("KNOWLEDGE HUB found %s results", len(kb_citations))
        else:
            logger.info("KNOWLEDGE HUB found no results")
    except Exception as e:
        logger.warning("Knowledge Hub search failed: %s", e)
        search_errors.append(f"Knowledge Hub search execution failed: {e}")

    # STEP 3: Search Azure AI Search (domain-specific indexes)
    azure_results = {"kb_text": "", "citations": []}
    if knowledge_hub_intent and knowledge_hub_results.get("kb_text"):
        logger.info("Skipping broad Azure Search because Knowledge Hub intent has uploaded-document evidence")
    else:
        try:
            logger.info("STEP 3: Searching AZURE AI SEARCH (domain-specific)")
            domain_list = domains or [domain]
            index_names: List[str] = []
            for entry in domain_list:
                index_name = _select_index(entry)
                if index_name and index_name not in index_names:
                    index_names.append(index_name)

            azure_sections: List[str] = []
            citations: List[Dict[str, str]] = []

            for index_name in index_names:
                raw_hits = _search_hybrid(index_name, user_query, top_k=top_k, vector=vector, errors_list=search_errors)
                if not raw_hits:
                    continue
                raw_hits = _maybe_rerank_hits(user_query, raw_hits)
                if recency_bias:
                    def _rank_key(hit: Dict[str, Any]) -> tuple[float, datetime]:
                        score = hit.get("_score") or hit.get("@search.score") or 0.0
                        date = _extract_date_value(hit) or datetime.min.replace(tzinfo=timezone.utc)
                        return (float(score), date)

                    raw_hits = sorted(raw_hits, key=_rank_key, reverse=True)

                contents = [hit.get("_content", "") for hit in raw_hits if hit.get("_content")]
                for hit in raw_hits[:top_k]:
                    source_url = hit.get("_source") or hit.get("url") or ""
                    content_text = hit.get("_content", "")
                    # Create a snippet: skip title line, take first ~150 chars of remaining content
                    snippet = ""
                    if content_text:
                        lines = content_text.strip().split("\n")
                        # Skip the first line (title) and join remaining
                        remaining = " ".join(line.strip() for line in lines[1:] if line.strip())[:200]
                        snippet = remaining[:150] + "..." if len(remaining) > 150 else remaining

                    citations.append(
                        _annotate_citation(
                            {
                                "title": hit.get("_title") or "Document",
                                "source": hit.get("_source") or "",
                                "url": source_url,
                                "index": index_name,
                                "snippet": snippet,
                                "source_type": _source_type_for_index(index_name),
                                "sourceType": _source_type_for_index(index_name),
                            }
                        )
                    )

                merged = "\n\n".join(_unique_texts(contents, limit=8))[:20000]
                if merged:
                    kb_text = _compress_if_needed(merged, max_chars=8000)
                    azure_sections.append(
                        f"=== AZURE INDEX: {index_name} ===\n{kb_text}"
                    )

            if azure_sections:
                azure_results = {
                    "kb_text": "\n\n".join(azure_sections)[:15000],
                    "citations": citations[:12],
                }
                logger.info(
                    "AZURE SEARCH returned %s citations across %s indexes",
                    len(citations),
                    len(azure_sections),
                )
            else:
                logger.info("AZURE SEARCH found no results")
        except Exception as e:
            logger.warning("Azure Search failed: %s", e)
            search_errors.append(f"Azure Search overall execution failed: {e}")

    # Analyze if the errors represent an infrastructure/authentication failure
    for err in search_errors:
        if _is_infrastructure_search_error(err):
            infrastructure_failed = True
            break

    # STEP 4: Merge results with selectable priority
    if local_results.get("kb_text") or knowledge_hub_results.get("kb_text") or azure_results.get("kb_text"):
        if knowledge_hub_intent and knowledge_hub_results.get("kb_text"):
            merged = _merge_ordered_results(
                [("KNOWLEDGE HUB (User Docs)", knowledge_hub_results)],
                kb_text_limit=12000,
                citations_limit=min(max(8, top_k), 12),
                legal_priority=False,
            )
            logger.info(
                "MERGED: %s citations, priority=knowledge-hub-intent",
                len(merged.get("citations", [])),
            )
            merged["search_status"] = "failed" if infrastructure_failed else ("success" if not search_errors else "warning")
            merged["search_errors"] = search_errors
            merged["infrastructure_failed"] = infrastructure_failed
            _cache_set(_SEARCH_CACHE, cache_key, merged)
            return merged

        if include_client_kb:
            ordered = [
                ("CLIENT KB (Local Excel)", local_results),
                ("AZURE SEARCH (Index)", azure_results),
                ("KNOWLEDGE HUB (User Docs)", knowledge_hub_results),
            ]
            merged = _merge_ordered_results(
                ordered,
                kb_text_limit=15000,
                citations_limit=max(25, top_k),
                legal_priority=legal_priority,
            )
            logger.info(
                "MERGED: %s citations, priority=client-kb",
                len(merged.get("citations", [])),
            )
            merged["search_status"] = "failed" if infrastructure_failed else ("success" if not search_errors else "warning")
            merged["search_errors"] = search_errors
            merged["infrastructure_failed"] = infrastructure_failed
            _cache_set(_SEARCH_CACHE, cache_key, merged)
            return merged
        elif priority == "regulatory":
            ordered = [
                ("AZURE SEARCH (Regulatory Indexes)", azure_results),
                ("KNOWLEDGE HUB (User Docs)", knowledge_hub_results),
                ("LOCAL KNOWLEDGE BASE", local_results),
            ]
        else:
            ordered = [
                ("LOCAL KNOWLEDGE BASE", local_results),
                ("AZURE SEARCH (Supplementary)", azure_results),
                ("KNOWLEDGE HUB (User Docs)", knowledge_hub_results),
            ]

        merged = _merge_ordered_results(ordered, legal_priority=legal_priority)
        logger.info(
            "MERGED: %s citations, priority=%s",
            len(merged.get("citations", [])),
            priority or "local-first",
        )
        merged["search_status"] = "failed" if infrastructure_failed else ("success" if not search_errors else "warning")
        merged["search_errors"] = search_errors
        merged["infrastructure_failed"] = infrastructure_failed
        _cache_set(_SEARCH_CACHE, cache_key, merged)
        return merged

    logger.warning("No results from Local KB, Knowledge Hub, or Azure Search")
    empty = {
        "kb_text": "",
        "citations": [],
        "search_status": "failed" if infrastructure_failed else ("success" if not search_errors else "warning"),
        "search_errors": search_errors,
        "infrastructure_failed": infrastructure_failed,
    }
    _cache_set(_SEARCH_CACHE, cache_key, empty)
    return empty
