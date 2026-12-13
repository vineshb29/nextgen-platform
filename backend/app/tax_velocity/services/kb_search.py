# backend/app/services/kb_search.py
"""
Local Knowledge Base Search Service
Searches the SQLite knowledge base and integrates with Azure Search results
"""
from __future__ import annotations

import os
import logging
from typing import Dict, Any, List, Optional
from sqlalchemy.orm import Session

# Set dummy env vars to bypass app init if not set
os.environ.setdefault("AZURE_OPENAI_ENDPOINT", "https://dummy.openai.azure.com/")
os.environ.setdefault("AZURE_OPENAI_API_KEY", "dummy-key")

from app.core.database import SessionLocal
from app.schemas.knowledge_base import KnowledgeBase

logger = logging.getLogger(__name__)


def search_local_kb(
    query: str,
    *,
    domain: Optional[str] = None,
    top_k: int = 5,
    category: Optional[str] = None
) -> Dict[str, Any]:
    """
    Search local SQLite knowledge base.
    SIMPLIFIED: Just search all content, no complex filtering
    
    Args:
        query: Search query text
        domain: Optional tax workstream filter for backward-compatible callers.
        top_k: Maximum number of results
        category: Optional category filter
        
    Returns:
        Dictionary with kb_text and citations
    """
    if not query or not query.strip():
        return {"kb_text": "", "citations": []}
    
    db: Session = SessionLocal()
    
    try:
        # SIMPLE APPROACH: Get ALL documents (don't filter by category)
        # We'll rank them by relevance instead
        all_docs = db.query(KnowledgeBase).all()
        
        if not all_docs:
            logger.info(f"📚 Local KB has no documents")
            return {"kb_text": "", "citations": []}
        
        # SIMPLE RANKING: Score each document by how many query words appear
        query_lower = query.lower()
        query_words = set(query_lower.split())
        
        scored_docs = []
        for doc in all_docs:
            content_lower = doc.content.lower()
            title_lower = doc.title.lower()
            
            # Count matches (any word in query)
            score = 0
            for word in query_words:
                if len(word) > 2:  # Skip very short words
                    score += content_lower.count(word) * 2
                    score += title_lower.count(word) * 5
            
            if score > 0:
                scored_docs.append((score, doc))
        
        if not scored_docs:
            logger.info(f"📚 Local KB search found no matching documents for: {query[:100]}")
            return {"kb_text": "", "citations": []}
        
        # Sort by score and take top_k
        scored_docs.sort(reverse=True, key=lambda x: x[0])
        top_results = [doc for _, doc in scored_docs[:top_k]]
        
        logger.info(f"📚 Local KB search found {len(top_results)} results with scores: {[s for s, _ in scored_docs[:top_k]]}")
        
        # Build citations
        citations: List[Dict[str, str]] = []
        contents: List[str] = []
        
        for result in top_results:
            # Create a URL for the KB document if available
            kb_url = f"/api/knowledge-hub/documents/{result.kb_id}" if hasattr(result, 'kb_id') and result.kb_id else None
            
            # Create snippet from content
            content_text = result.content or ""
            snippet = content_text[:150] + "..." if len(content_text) > 150 else content_text
            
            citations.append({
                "title": result.title,
                "source": f"Local KB: {result.file_path}",
                "url": kb_url or f"Local KB: {result.file_path}",
                "index": "local_knowledge_base",
                "file_type": result.file_type or "unknown",
                "category": result.category or "General",
                "snippet": snippet,
            })
            
            # Add content with title for context
            content_snippet = result.content[:2000]  # Limit content length
            contents.append(f"## {result.title}\n{content_snippet}")
        
        # Combine all content
        kb_text = "\n\n---\n\n".join(contents)
        
        logger.info(f"📚 Local KB search found {len(top_results)} results for: {query[:100]}")
        
        return {
            "kb_text": kb_text[:10000],  # Limit total text
            "citations": citations
        }
        
    except Exception as e:
        logger.error(f"Error searching local KB: {e}")
        import traceback
        traceback.print_exc()
        return {"kb_text": "", "citations": []}
    finally:
        db.close()


def merge_search_results(
    local_results: Dict[str, Any],
    azure_results: Dict[str, Any]
) -> Dict[str, Any]:
    """
    Merge results from LOCAL KB and Azure Search.
    LOCAL KB has PRIORITY (appears first).
    
    Args:
        local_results: Results from local SQLite KB (PRIORITY)
        azure_results: Results from Azure AI Search (supplementary)
        
    Returns:
        Merged results dictionary with LOCAL KB first
    """
    # Combine kb_text - LOCAL KB FIRST
    texts = []
    if local_results.get("kb_text"):
        texts.append(f"=== LOCAL KNOWLEDGE BASE (Priority) ===\n{local_results['kb_text']}")
    if azure_results.get("kb_text"):
        texts.append(f"=== AZURE SEARCH RESULTS (Supplementary) ===\n{azure_results['kb_text']}")
    
    combined_text = "\n\n".join(texts)
    
    # Combine citations - LOCAL KB FIRST
    all_citations = []
    all_citations.extend(local_results.get("citations", []))
    all_citations.extend(azure_results.get("citations", []))
    
    # Remove duplicate citations
    seen_titles = set()
    unique_citations = []
    for citation in all_citations:
        title = citation.get("title", "")
        if title not in seen_titles:
            seen_titles.add(title)
            unique_citations.append(citation)
    
    return {
        "kb_text": combined_text[:15000],  # Limit total combined text
        "citations": unique_citations[:12]  # Limit total citations
    }



