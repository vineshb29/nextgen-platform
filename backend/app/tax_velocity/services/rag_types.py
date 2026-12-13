from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional


Citation = Dict[str, Any]
RawHit = Dict[str, Any]


@dataclass(frozen=True)
class RetrievalRequest:
    user_query: str
    domain: str = "General"
    domains: Optional[List[str]] = None
    top_k: int = 10
    priority: Optional[str] = None
    include_client_kb: bool = False
    legal_priority: bool = False
    client_kb_mode: str = "auto"
    recency_bias: bool = True


@dataclass
class RetrievalResult:
    kb_text: str = ""
    citations: List[Citation] = field(default_factory=list)
    raw_hits: List[RawHit] = field(default_factory=list)
    packed_context: str = ""
    metrics: Dict[str, Any] = field(default_factory=dict)
    cache: Dict[str, Any] = field(default_factory=dict)
    search_status: str = "success"
    search_errors: List[str] = field(default_factory=list)
    infrastructure_failed: bool = False

    def to_dict(self) -> Dict[str, Any]:
        return {
            "kb_text": self.kb_text,
            "citations": self.citations,
            "raw_hits": self.raw_hits,
            "packed_context": self.packed_context,
            "metrics": self.metrics,
            "cache": self.cache,
            "search_status": self.search_status,
            "search_errors": self.search_errors,
            "infrastructure_failed": self.infrastructure_failed,
        }
