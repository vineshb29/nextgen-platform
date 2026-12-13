"""Quick test of search functionality"""
import asyncio
from app.services.research.search_engines import FirecrawlSearch, DuckDuckGoSearch

async def test_search():
    print("=" * 60)
    print("Testing Firecrawl Search Engine")
    print("=" * 60)
    
    fc = FirecrawlSearch()
    print(f"Firecrawl available: {fc.is_available()}")
    
    if fc.is_available():
        try:
            results = await fc.search("latest AI developments", num_results=2)
            print(f"✅ Firecrawl returned {len(results)} results")
            if results:
                print(f"\nFirst result:")
                print(f"  Title: {results[0].title[:80]}...")
                print(f"  URL: {results[0].url}")
                print(f"  Snippet: {results[0].snippet[:100]}...")
        except Exception as e:
            print(f"❌ Firecrawl error: {e}")
    
    print("\n" + "=" * 60)
    print("Testing DuckDuckGo Search Engine (fallback)")
    print("=" * 60)
    
    ddg = DuckDuckGoSearch()
    print(f"DuckDuckGo available: {ddg.is_available()}")
    
    try:
        results = await ddg.search("latest AI developments", num_results=2)
        print(f"✅ DuckDuckGo returned {len(results)} results")
        if results:
            print(f"\nFirst result:")
            print(f"  Title: {results[0].title[:80]}...")
            print(f"  URL: {results[0].url}")
    except Exception as e:
        print(f"❌ DuckDuckGo error: {e}")

if __name__ == "__main__":
    asyncio.run(test_search())
