"""
Test file to verify chat endpoints are working correctly.
"""
import requests
import json

BASE_URL = "http://localhost:8000"

def test_health_endpoint():
    """Test the health endpoint."""
    print("\n1. Testing health endpoint...")
    response = requests.get(f"{BASE_URL}/api/health")
    print(f"   Status: {response.status_code}")
    print(f"   Response: {response.json()}")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"
    print("   ✓ Health endpoint working")

def test_chat_endpoint():
    """Test the chat endpoint with a simple message."""
    print("\n2. Testing chat endpoint...")
    
    payload = {
        "message": "What is VAT?",
        "history": [],
        "attachments": [],
        "domain": None,
        "override": None,
        "persona": None,
        "route_meta": {}
    }
    
    response = requests.post(
        f"{BASE_URL}/api/chat",
        json=payload,
        headers={"Content-Type": "application/json"}
    )
    
    print(f"   Status: {response.status_code}")
    
    if response.status_code == 200:
        data = response.json()
        print(f"   Domain: {data.get('domain')}")
        print(f"   Answer (first 100 chars): {data.get('answer', '')[:100]}...")
        print("   ✓ Chat endpoint working")
    else:
        print(f"   ✗ Error: {response.text}")
        
    assert response.status_code == 200

def test_chat_stream_endpoint():
    """Test the chat stream endpoint."""
    print("\n3. Testing chat stream endpoint...")
    
    payload = {
        "message": "Hello, can you help me?",
        "history": [],
        "attachments": [],
        "domain": None,
        "override": None,
        "persona": None,
        "route_meta": {}
    }
    
    response = requests.post(
        f"{BASE_URL}/api/chat/stream",
        json=payload,
        headers={"Content-Type": "application/json"},
        stream=True
    )
    
    print(f"   Status: {response.status_code}")
    
    if response.status_code == 200:
        print("   ✓ Chat stream endpoint accessible")
        # Don't consume the full stream in test
    else:
        print(f"   ✗ Error: {response.text}")

def test_all_endpoints():
    """Run all endpoint tests."""
    print("=" * 60)
    print("Testing Backend API Endpoints")
    print("=" * 60)
    
    try:
        test_health_endpoint()
    except Exception as e:
        print(f"   ✗ Health endpoint failed: {e}")
    
    try:
        test_chat_endpoint()
    except Exception as e:
        print(f"   ✗ Chat endpoint failed: {e}")
    
    try:
        test_chat_stream_endpoint()
    except Exception as e:
        print(f"   ✗ Chat stream endpoint failed: {e}")
    
    print("\n" + "=" * 60)
    print("Test Summary Complete")
    print("=" * 60)

if __name__ == "__main__":
    test_all_endpoints()
