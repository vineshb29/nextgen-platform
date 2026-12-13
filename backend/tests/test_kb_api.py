# backend/test_kb_api.py
"""
Quick test script for Knowledge Base API
"""
import requests
import json

BASE_URL = "http://localhost:8000"

def test_kb_endpoints():
    print("=" * 60)
    print("🧪 Testing Knowledge Base API Endpoints")
    print("=" * 60)
    
    # Test 1: Get stats
    print("\n1️⃣ Testing /api/knowledge/stats/summary")
    try:
        response = requests.get(f"{BASE_URL}/api/knowledge/stats/summary")
        if response.status_code == 200:
            stats = response.json()
            print(f"✅ Stats retrieved: {json.dumps(stats, indent=2)}")
        else:
            print(f"❌ Failed with status {response.status_code}")
    except Exception as e:
        print(f"❌ Error: {e}")
    
    # Test 2: Get all categories
    print("\n2️⃣ Testing /api/knowledge/categories")
    try:
        response = requests.get(f"{BASE_URL}/api/knowledge/categories")
        if response.status_code == 200:
            categories = response.json()
            print(f"✅ Categories: {categories}")
        else:
            print(f"❌ Failed with status {response.status_code}")
    except Exception as e:
        print(f"❌ Error: {e}")
    
    # Test 3: Get all file types
    print("\n3️⃣ Testing /api/knowledge/types")
    try:
        response = requests.get(f"{BASE_URL}/api/knowledge/types")
        if response.status_code == 200:
            types = response.json()
            print(f"✅ File types: {types}")
        else:
            print(f"❌ Failed with status {response.status_code}")
    except Exception as e:
        print(f"❌ Error: {e}")
    
    # Test 4: Get all items
    print("\n4️⃣ Testing /api/knowledge/all")
    try:
        response = requests.get(f"{BASE_URL}/api/knowledge/all?limit=5")
        if response.status_code == 200:
            items = response.json()
            print(f"✅ Retrieved {len(items)} items")
            if items:
                print(f"   First item: {items[0]['title']}")
        else:
            print(f"❌ Failed with status {response.status_code}")
    except Exception as e:
        print(f"❌ Error: {e}")
    
    # Test 5: Search
    print("\n5️⃣ Testing /api/knowledge/search with query")
    try:
        response = requests.get(f"{BASE_URL}/api/knowledge/search?query=Company&limit=5")
        if response.status_code == 200:
            results = response.json()
            print(f"✅ Search found {len(results)} results")
            for item in results:
                print(f"   - {item['title']} ({item['file_type']})")
        else:
            print(f"❌ Failed with status {response.status_code}")
    except Exception as e:
        print(f"❌ Error: {e}")
    
    print("\n" + "=" * 60)
    print("✅ Testing complete!")
    print("\n💡 Tip: Make sure your FastAPI server is running:")
    print("   cd backend && uvicorn app.main:app --reload")
    print("=" * 60)

if __name__ == "__main__":
    test_kb_endpoints()
