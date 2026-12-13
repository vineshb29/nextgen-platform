"""
Google Custom Search Engine
Uses Google Custom Search API for high-quality results.
"""

import os
import logging
from typing import List, Optional
import requests
from .base import SearchEngine, SearchResult

logger = logging.getLogger(__name__)


class GoogleSearch(SearchEngine):
    """Google Custom Search API implementation."""
    
    def __init__(self):
        super().__init__("Google")
        self.api_key = os.getenv("GOOGLE_API_KEY")
        self.search_engine_id = os.getenv("GOOGLE_SEARCH_ENGINE_ID")
    
    def is_available(self) -> bool:
        """Check if Google API credentials are configured."""
        return bool(self.api_key and self.search_engine_id)
    
    async def search(
        self,
        query: str,
        num_results: int = 5,
        filter_year: Optional[int] = None,
        **kwargs
    ) -> List[SearchResult]:
        """
        Perform search using Google Custom Search API.
        
        Args:
            query: Search query
            num_results: Number of results to return
            filter_year: Optional year filter
            
        Returns:
            List of SearchResult objects
        """
        if not self.is_available():
            logger.warning("Google API credentials not configured")
            return []
        
        try:
            url = "https://www.googleapis.com/customsearch/v1"
            params = {
                "key": self.api_key,
                "cx": self.search_engine_id,
                "q": query,
                "num": min(num_results, 10)  # API max is 10 per request
            }
            
            # Add date filter if specified
            if filter_year:
                params["dateRestrict"] = f"y{filter_year}"
            
            response = requests.get(url, params=params, timeout=10)
            response.raise_for_status()
            data = response.json()
            
            results = []
            for i, item in enumerate(data.get("items", [])[:num_results]):
                results.append(SearchResult(
                    title=item.get("title", f"Result {i+1}"),
                    url=item.get("link", ""),
                    snippet=item.get("snippet", ""),
                    source=self.name,
                    position=i + 1
                ))
            
            logger.info(f"✅ Google found {len(results)} results for: {query}")
            return results
            
        except Exception as e:
            logger.error(f"Google search failed: {e}")
            return []
