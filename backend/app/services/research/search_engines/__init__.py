"""
Search Engine Module
Provides multiple search engine implementations with fallback support.
"""

from .base import SearchEngine, SearchResult
from .firecrawl_search import FirecrawlSearch
from .google_search import GoogleSearch
from .duckduckgo_search import DuckDuckGoSearch

__all__ = [
    "SearchEngine",
    "SearchResult",
    "FirecrawlSearch",
    "GoogleSearch",
    "DuckDuckGoSearch",
]
