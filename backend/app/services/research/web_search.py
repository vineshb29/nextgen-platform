"""
Enhanced Web Search Service
Multi-engine search with automatic fallback and retry logic.
Inspired by DeepResearchAgent architecture.
"""

import logging
import time
from typing import List, Dict, Any, Optional
from tenacity import retry, stop_after_attempt, wait_exponential

from .search_engines import (
    FirecrawlSearch,
    GoogleSearch,
    DuckDuckGoSearch,
    SearchResult
)
from .web_fetcher import WebContentFetcher

logger = logging.getLogger(__name__)


class WebSearchService:
    """
    Advanced web search with multiple engines and fallback support.
    
    Search engines are tried in order:
    1. Firecrawl (best content extraction)
    2. Google Custom Search
    3. DuckDuckGo (free fallback, always available)
    """
    
    def __init__(
        self,
        fetch_content: bool = False,
        max_retries: int = 3,
        retry_delay: int = 10
    ):
        """
        Initialize web search service.
        
        Args:
            fetch_content: Whether to fetch full page content
            max_retries: Maximum retry attempts if all engines fail
            retry_delay: Delay between retries in seconds
        """
        self.fetch_content = fetch_content
        self.max_retries = max_retries
        self.retry_delay = retry_delay
        
        # Initialize search engines in priority order
        self.engines = [
            FirecrawlSearch(),
            GoogleSearch(),
            DuckDuckGoSearch(),  # Always available as final fallback
        ]
        
        self.content_fetcher = WebContentFetcher()
    
    async def search(
        self,
        query: str,
        num_results: int = 5,
        filter_year: Optional[int] = None
    ) -> Dict[str, Any]:
        """
        Perform web search with automatic fallback.
        
        Args:
            query: Search query string
            num_results: Number of results to return
            filter_year: Optional year filter
            
        Returns:
            Dictionary with search results and metadata
        """
        logger.info(f"🔍 Searching for: {query}")
        
        # Try search with retries
        for retry_count in range(self.max_retries):
            results = await self._try_all_engines(query, num_results, filter_year)
            
            if results:
                # Optionally fetch full content
                if self.fetch_content:
                    results = await self._fetch_content_for_results(results)
                
                # Format response
                return self._format_response(query, results)
            
            # All engines failed, retry if attempts remain
            if retry_count < self.max_retries - 1:
                logger.warning(
                    f"All engines failed. Retrying in {self.retry_delay}s "
                    f"({retry_count + 1}/{self.max_retries})..."
                )
                time.sleep(self.retry_delay)
        
        # All retries exhausted
        logger.error(f"Search failed after {self.max_retries} attempts")
        return {
            "query": query,
            "results": [],
            "summary": "Search failed: All engines exhausted after retries.",
            "success": False
        }
    
    async def _try_all_engines(
        self,
        query: str,
        num_results: int,
        filter_year: Optional[int]
    ) -> List[SearchResult]:
        """Try each search engine until one succeeds."""
        failed_engines = []
        
        for engine in self.engines:
            if not engine.is_available():
                logger.debug(f"⏭️  Skipping {engine.name} (not configured)")
                continue
            
            try:
                logger.info(f"🔎 Trying {engine.name}...")
                results = await engine.search(
                    query=query,
                    num_results=num_results,
                    filter_year=filter_year
                )
                
                if results:
                    if failed_engines:
                        logger.info(
                            f"✅ {engine.name} succeeded after failed attempts: "
                            f"{', '.join(failed_engines)}"
                        )
                    else:
                        logger.info(f"✅ {engine.name} found {len(results)} results")
                    
                    return results
                
                failed_engines.append(engine.name)
                
            except Exception as e:
                logger.error(f"❌ {engine.name} failed: {e}")
                failed_engines.append(engine.name)
        
        logger.error(f"All engines failed: {', '.join(failed_engines)}")
        return []
    
    async def _fetch_content_for_results(
        self,
        results: List[SearchResult]
    ) -> List[SearchResult]:
        """Fetch full page content for search results."""
        for result in results:
            if not result.content:  # Skip if already has content (e.g., from Firecrawl)
                content = await self.content_fetcher.fetch_content(result.url)
                if content:
                    result.content = content
        
        return results
    
    def _format_response(
        self,
        query: str,
        results: List[SearchResult]
    ) -> Dict[str, Any]:
        """Format search results into response dictionary."""
        # Convert SearchResult objects to dictionaries for API response
        result_dicts = [
            {
                "title": r.title,
                "url": r.url,
                "snippet": r.snippet,
                "source": r.source,
                "content": r.content
            }
            for r in results
        ]
        
        # Create LLM-friendly summary
        summary = self._create_llm_summary(query, results)
        
        return {
            "query": query,
            "results": result_dicts,
            "summary": summary,
            "success": True,
            "engine_used": results[0].source if results else "None"
        }
    
    def _create_llm_summary(
        self,
        query: str,
        results: List[SearchResult]
    ) -> str:
        """Create formatted summary for LLM context."""
        if not results:
            return "No search results found."
        
        parts = [
            f"🌐 Web Search Results for: '{query}'",
            f"Found {len(results)} sources (via {results[0].source}):\n"
        ]
        
        for i, result in enumerate(results, 1):
            parts.append(f"{i}. **{result.title}**")
            parts.append(f"   URL: {result.url}")
            
            if result.snippet:
                parts.append(f"   {result.snippet}")
            
            if result.content:
                # Include snippet of full content if available
                content_preview = result.content[:200] + "..." if len(result.content) > 200 else result.content
                parts.append(f"   Content: {content_preview}")
            
            parts.append("")  # Blank line between results
        
        return "\n".join(parts)


# Singleton instance for easy import
_web_search_service = WebSearchService()


async def web_search(
    query: str,
    num_results: int = 5,
    filter_year: Optional[int] = None,
    fetch_content: bool = False
) -> Dict[str, Any]:
    """
    Convenient function for performing web search.
    
    Args:
        query: Search query string
        num_results: Number of results to return
        filter_year: Optional year filter
        fetch_content: Whether to fetch full page content
        
    Returns:
        Dictionary with search results and metadata
    """
    service = WebSearchService(fetch_content=fetch_content)
    return await service.search(query, num_results, filter_year)
