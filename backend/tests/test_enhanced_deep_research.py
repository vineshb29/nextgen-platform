"""
Test the enhanced deep research with comprehensive output
"""

import asyncio
import sys
from pathlib import Path

# Add backend to path
backend_path = Path(__file__).parent.parent
sys.path.insert(0, str(backend_path))

from app.services.research.deep_research import deep_research


async def test_enhanced_deep_research():
    """Test deep research with a complex query."""
    
    print("=" * 80)
    print("TESTING ENHANCED DEEP RESEARCH")
    print("=" * 80)
    print()
    
    # Test query
    query = "What are the key provisions of Dutch dividend withholding tax under Article 4a?"
    
    print(f"📝 Query: {query}")
    print(f"⚙️  Configuration:")
    print(f"   - Max iterations: 4 (was 2)")
    print(f"   - Results per search: 8 (was 3)")
    print(f"   - Content length: 3000 chars (was 500)")
    print(f"   - Insights per search: 5-8 (was 2-3)")
    print(f"   - Follow-up queries: 3 per iteration (was 2)")
    print()
    print("🔍 Starting deep research...")
    print()
    
    # Run deep research
    result = await deep_research(
        query=query,
        max_iterations=4,
        results_per_search=8,
        fetch_content=True
    )
    
    if result.get("success"):
        print("✅ Deep research completed successfully!")
        print()
        print(f"📊 Statistics:")
        print(f"   - Queries explored: {len(result.get('queries_explored', []))}")
        print(f"   - Sources analyzed: {len(result.get('sources', []))}")
        print(f"   - Insights extracted: {len(result.get('insights', []))}")
        print(f"   - Report length: {len(result.get('summary', ''))} characters")
        print()
        print("=" * 80)
        print("COMPREHENSIVE RESEARCH REPORT")
        print("=" * 80)
        print()
        print(result.get('summary', ''))
        print()
        print("=" * 80)
        print()
        
        # Show some insights
        if result.get('insights'):
            print("📋 Sample Insights (Top 5):")
            print()
            for i, insight in enumerate(result['insights'][:5], 1):
                print(f"{i}. {insight.get('content', '')}")
                print(f"   Relevance: {insight.get('relevance', 0):.2f}")
                print()
        
        # Show queries explored
        if result.get('queries_explored'):
            print("🔎 Queries Explored:")
            for i, q in enumerate(result['queries_explored'], 1):
                print(f"   {i}. {q}")
            print()
        
        print("✅ Test complete!")
        print()
        print("💡 Notice the difference:")
        print("   - Much more detailed insights (2-4 sentences each)")
        print("   - More sources analyzed (8 per search vs 3)")
        print("   - More iterations (4 vs 2)")
        print("   - Comprehensive LLM-generated report (not just bullet points)")
        print("   - More follow-up queries (3 per iteration vs 2)")
        print()
        
    else:
        print("❌ Deep research failed!")
        print(f"   Error: {result.get('summary', 'Unknown error')}")


if __name__ == "__main__":
    asyncio.run(test_enhanced_deep_research())
