# backend/test_kb_integration.py
"""
Test the knowledge base integration with the chat pipeline
"""
import os
import sys

# Set dummy env vars to bypass app init
os.environ.setdefault("AZURE_OPENAI_ENDPOINT", "https://dummy.openai.azure.com/")
os.environ.setdefault("AZURE_OPENAI_API_KEY", "dummy-key")
os.environ.setdefault("AZ_SEARCH_ENDPOINT", "")
os.environ.setdefault("AZ_SEARCH_API_KEY", "")

from app.services.kb_search import search_local_kb

def test_local_kb_search():
    print("=" * 60)
    print("🧪 Testing Local Knowledge Base Integration")
    print("=" * 60)
    
    # Test 1: Simple search
    print("\n1️⃣ Test: Simple search for 'Company'")
    result = search_local_kb("Company", domain="General", top_k=3)
    
    if result.get("kb_text"):
        print(f"✅ Found content: {len(result['kb_text'])} characters")
        print(f"✅ Citations: {len(result.get('citations', []))}")
        for i, citation in enumerate(result.get('citations', [])[:3]):
            print(f"   {i+1}. {citation.get('title')} - {citation.get('source')}")
    else:
        print("❌ No content found")
    
    # Test 2: Search with specific term
    print("\n2️⃣ Test: Search for 'client'")
    result = search_local_kb("client list", domain="General", top_k=5)
    
    if result.get("kb_text"):
        print(f"✅ Found content: {len(result['kb_text'])} characters")
        print(f"✅ Citations: {len(result.get('citations', []))}")
    else:
        print("❌ No content found")
    
    # Test 3: Test search_agent integration
    print("\n3️⃣ Test: Search agent integration")
    try:
        from app.services.search_agent import search_agent
        
        result = search_agent("Company clients", domain="General", top_k=3)
        
        if result.get("kb_text"):
            print(f"✅ Search agent returned content: {len(result['kb_text'])} characters")
            print(f"✅ Citations: {len(result.get('citations', []))}")
            
            # Check if local KB citations are included
            local_kb_found = False
            for citation in result.get('citations', []):
                if 'local_knowledge_base' in citation.get('index', ''):
                    local_kb_found = True
                    print(f"   📚 Local KB citation: {citation.get('title')}")
            
            if local_kb_found:
                print("✅ Local KB citations are included in search results!")
            else:
                print("⚠️  No local KB citations found (may only have Azure Search results)")
        else:
            print("⚠️  No content returned from search agent")
            
    except Exception as e:
        print(f"❌ Error testing search agent: {e}")
        import traceback
        traceback.print_exc()
    
    print("\n" + "=" * 60)
    print("✅ Testing complete!")
    print("\n💡 Next steps:")
    print("   1. Start your backend: uvicorn app.main:app --reload")
    print("   2. Test via API: http://localhost:8000/api/chat")
    print("   3. The KB will be automatically searched with every query")
    print("=" * 60)

if __name__ == "__main__":
    test_local_kb_search()



