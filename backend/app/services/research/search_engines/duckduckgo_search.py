"""
DuckDuckGo Search Engine
Free search engine requiring no API key.
"""

import logging
from typing import List, Optional
from .base import SearchEngine, SearchResult

logger = logging.getLogger(__name__)


class DuckDuckGoSearch(SearchEngine):
    """DuckDuckGo search implementation (free, no API key required)."""
    
    def __init__(self):
        super().__init__("DuckDuckGo")
    
    def is_available(self) -> bool:
        """DuckDuckGo is always available (no API key needed)."""
        return True
    
    async def search(
        self,
        query: str,
        num_results: int = 5,
        **kwargs
    ) -> List[SearchResult]:
        """
        Perform search using DuckDuckGo.
        
        Args:
            query: Search query
            num_results: Number of results to return
            
        Returns:
            List of SearchResult objects
        """
        try:
            from duckduckgo_search import DDGS
            
            # Perform search
            raw_results = DDGS().text(query, max_results=num_results)
            
            results = []
            for i, item in enumerate(raw_results):
                if isinstance(item, dict):
                    results.append(SearchResult(
                        title=item.get("title", f"Result {i+1}"),
                        url=item.get("href", ""),
                        snippet=item.get("body", ""),
                        source=self.name,
                        position=i + 1
                    ))
                elif isinstance(item, str):
                    # Just a URL
                    results.append(SearchResult(
                        title=f"Result {i+1}",
                        url=item,
                        snippet="",
                        source=self.name,
                        position=i + 1
                    ))
            
            logger.info(f"✅ DuckDuckGo found {len(results)} results for: {query}")
            return results
            
        except ImportError:
            logger.error("duckduckgo-search package not installed. Install with: pip install duckduckgo-search")
            return []
        except Exception as e:
            logger.error(f"DuckDuckGo search failed: {e}")
            return []
