"""
Web Content Fetcher
Fetches and extracts clean content from web pages.
"""

import logging
from typing import Optional
import requests
from bs4 import BeautifulSoup
from markdownify import markdownify as md

logger = logging.getLogger(__name__)


class WebContentFetcher:
    """Fetches and extracts content from web pages."""
    
    def __init__(self, max_content_length: int = 4096, timeout: int = 10):
        """
        Initialize the content fetcher.
        
        Args:
            max_content_length: Maximum content length to extract
            timeout: Request timeout in seconds
        """
        self.max_content_length = max_content_length
        self.timeout = timeout
        self.headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
        }
    
    async def fetch_content(self, url: str) -> Optional[str]:
        """
        Fetch and extract clean text content from a URL.
        
        Args:
            url: URL to fetch content from
            
        Returns:
            Extracted text content or None if failed
        """
        try:
            response = requests.get(
                url, 
                headers=self.headers, 
                timeout=self.timeout,
                allow_redirects=True
            )
            response.raise_for_status()
            
            # Parse HTML
            soup = BeautifulSoup(response.content, "html.parser")
            
            # Remove script and style elements
            for script in soup(["script", "style", "nav", "footer", "header"]):
                script.decompose()
            
            # Get text content
            text = soup.get_text(separator="\n", strip=True)
            
            # Clean up whitespace
            lines = [line.strip() for line in text.splitlines() if line.strip()]
            text = "\n".join(lines)
            
            # Truncate if too long
            if len(text) > self.max_content_length:
                text = text[:self.max_content_length] + "..."
            
            return text
            
        except Exception as e:
            logger.warning(f"Failed to fetch content from {url}: {e}")
            return None
    
    async def fetch_markdown(self, url: str) -> Optional[str]:
        """
        Fetch and extract content as markdown.
        
        Args:
            url: URL to fetch content from
            
        Returns:
            Markdown-formatted content or None if failed
        """
        try:
            response = requests.get(
                url,
                headers=self.headers,
                timeout=self.timeout,
                allow_redirects=True
            )
            response.raise_for_status()
            
            # Convert HTML to markdown
            markdown_content = md(response.text, heading_style="ATX")
            
            # Truncate if too long
            if len(markdown_content) > self.max_content_length:
                markdown_content = markdown_content[:self.max_content_length] + "..."
            
            return markdown_content
            
        except Exception as e:
            logger.warning(f"Failed to fetch markdown from {url}: {e}")
            return None
