"""
Firecrawl Search Engine
Most advanced search with excellent content extraction.
"""

import os
import logging
from typing import List, Optional
from .base import SearchEngine, SearchResult

logger = logging.getLogger(__name__)


class FirecrawlSearch(SearchEngine):
    """Firecrawl-based search engine with advanced content extraction."""
    
    def __init__(self):
        super().__init__("Firecrawl")
        self.api_key = os.getenv("FIRECRAWL_API_KEY")
    
    def is_available(self) -> bool:
        """Check if Firecrawl API key is configured."""
        return bool(self.api_key)
    
    async def search(
        self,
        query: str,
        num_results: int = 5,
        filter_year: Optional[int] = None,
        **kwargs
    ) -> List[SearchResult]:
        """
        Perform search using Firecrawl API.
        
        Args:
            query: Search query
            num_results: Number of results to return
            filter_year: Optional year filter
            
        Returns:
            List of SearchResult objects
        """
        if not self.is_available():
            logger.warning("Firecrawl API key not configured")
            return []
        
        try:
            from firecrawl import FirecrawlApp
            
            app = FirecrawlApp(api_key=self.api_key)
            
            # Prepare search parameters for v4.6.0 API
            search_params = {
                "query": query,
                "limit": num_results,
            }
            
            # Add year filter if provided (tbs parameter for Google-like filtering)
            if filter_year:
                search_params["tbs"] = f"cdr:1,cd_min:01/01/{filter_year},cd_max:12/31/{filter_year}"
            
            # Perform search - v4.6.0 uses .search() method
            response = app.search(**search_params)
            
            # Parse results - v4.6.0 returns SearchData with .web attribute
            data = []
            if hasattr(response, 'web') and response.web:
                data = response.web
            elif hasattr(response, 'data'):
                data = response.data
            elif isinstance(response, dict):
                data = response.get('data', []) or response.get('web', [])
            
            # Extract results
            results = []
            for i, item in enumerate(data[:num_results]):
                # Handle v4.6.0 SearchResultWeb objects and dict formats
                if hasattr(item, 'url'):
                    # SearchResultWeb object
                    results.append(SearchResult(
                        title=getattr(item, 'title', f"Result {i+1}"),
                        url=getattr(item, 'url', ''),
                        snippet=getattr(item, 'description', '') or getattr(item, 'snippet', ''),
                        source=self.name,
                        content=getattr(item, 'markdown', None) or getattr(item, 'content', None),
                        position=i + 1
                    ))
                elif isinstance(item, dict):
                    # Dict format
                    results.append(SearchResult(
                        title=item.get("title", f"Result {i+1}"),
                        url=item.get("url", ""),
                        snippet=item.get("description", "") or item.get("snippet", ""),
                        source=self.name,
                        content=item.get("markdown", None) or item.get("content", None),
                        position=i + 1
                    ))
            
            logger.info(f"✅ Firecrawl found {len(results)} results for: {query}")
            return results
            
        except ImportError:
            logger.error("firecrawl-py package not installed. Install with: pip install firecrawl-py")
            return []
        except Exception as e:
            logger.error(f"Firecrawl search failed: {e}")
            return []
