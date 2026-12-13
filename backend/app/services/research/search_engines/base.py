"""
Base Search Engine Classes
Defines the interface and data structures for search engines.
"""

from abc import ABC, abstractmethod
from typing import List, Optional
from pydantic import BaseModel, Field


class SearchResult(BaseModel):
    """Represents a single search result."""
    
    title: str = Field(description="Title of the search result")
    url: str = Field(description="URL of the search result")
    snippet: str = Field(default="", description="Snippet or description")
    source: str = Field(description="Search engine that provided this result")
    content: Optional[str] = Field(default=None, description="Full page content if fetched")
    position: int = Field(default=0, description="Position in search results")
    
    class Config:
        frozen = False  # Allow modification for content fetching


class SearchEngine(ABC):
    """Abstract base class for search engine implementations."""
    
    def __init__(self, name: str):
        self.name = name
    
    @abstractmethod
    async def search(
        self, 
        query: str, 
        num_results: int = 5,
        **kwargs
    ) -> List[SearchResult]:
        """
        Perform a search and return results.
        
        Args:
            query: Search query string
            num_results: Number of results to return
            **kwargs: Additional search parameters (e.g., filter_year)
            
        Returns:
            List of SearchResult objects
        """
        pass
    
    @abstractmethod
    def is_available(self) -> bool:
        """Check if this search engine is available (has required API keys, etc.)."""
        pass
