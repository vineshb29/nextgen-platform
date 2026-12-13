"""
Test the chat endpoint with web search enabled
"""
import asyncio
import sys
from pathlib import Path

# Add backend to path
backend_dir = Path(__file__).parent
sys.path.insert(0, str(backend_dir))

import pytest

from app.core.config import settings
from app.services.research import web_search

@pytest.mark.asyncio
async def test_chat_with_search():
    print("\n" + "="*80)
    print("Testing Web Search Integration")
    print("="*80)
    
    # Test query
    query = "what is the current stock price of ASML"
    
    print(f"\n📝 Query: {query}")
    print(f"🔑 Firecrawl API Key: {settings.FIRECRAWL_API_KEY[:10]}..." if settings.FIRECRAWL_API_KEY else "❌ No Firecrawl key")
    print(f"🔑 SerpAPI Key: {settings.SERPAPI_API_KEY[:10]}..." if settings.SERPAPI_API_KEY else "❌ No SerpAPI key")
    
    # Perform web search
    print(f"\n🌐 Performing web search...")
    try:
        result = await web_search(query, num_results=3)
        
        if result.get("success"):
            print(f"✅ Search successful!")
            print(f"📊 Found {len(result.get('results', []))} results")
            
            # Show results
            for i, source in enumerate(result.get("results", []), 1):
                print(f"\n  {i}. {source.get('title', 'No title')}")
                print(f"     URL: {source.get('url', 'No URL')}")
                snippet = source.get('snippet', 'No snippet')
                print(f"     Snippet: {snippet[:100]}..." if len(snippet) > 100 else f"     Snippet: {snippet}")
            
            # Show summary
            summary = result.get("summary", "")
            if summary:
                print(f"\n📋 Summary ({len(summary)} chars):")
                print(f"   {summary[:200]}..." if len(summary) > 200 else f"   {summary}")
        else:
            print(f"❌ Search failed: {result.get('error', 'Unknown error')}")
    except Exception as e:
        print(f"❌ Error during search: {e}")
        import traceback
        traceback.print_exc()
    
    print("\n" + "="*80)

if __name__ == "__main__":
    asyncio.run(test_chat_with_search())
