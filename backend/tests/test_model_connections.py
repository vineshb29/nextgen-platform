"""
Test script to verify model connections
Run this after starting the backend server
"""
import requests
import json
from typing import List, Dict

# Backend URL
BASE_URL = "http://localhost:8000"

def test_available_models():
    """Test fetching available models"""
    print("\n" + "="*60)
    print("Testing: GET /api/models/available")
    print("="*60)
    
    try:
        response = requests.get(f"{BASE_URL}/api/models/available")
        response.raise_for_status()
        
        models = response.json()
        print(f"✅ Success! Found {len(models)} models:")
        for model in models:
            status = "DEFAULT" if model['is_default'] else ""
            print(f"  - {model['display_name']} ({model['name']}) {status}")
        
        return models
    except Exception as e:
        print(f"❌ Error: {e}")
        return []

def test_single_model(model_name: str):
    """Test a single model connection"""
    print("\n" + "="*60)
    print(f"Testing: POST /api/models/test - Model: {model_name}")
    print("="*60)
    
    try:
        payload = {
            "model_name": model_name,
            "test_message": "Hi! Please respond with a brief greeting."
        }
        
        response = requests.post(
            f"{BASE_URL}/api/models/test",
            json=payload,
            headers={"Content-Type": "application/json"}
        )
        response.raise_for_status()
        
        result = response.json()
        
        if result['success']:
            print(f"✅ SUCCESS")
            print(f"  Model: {result['model_name']}")
            print(f"  Latency: {result['latency_ms']}ms")
            print(f"  Response: {result['response'][:100]}...")
        else:
            print(f"❌ FAILED")
            print(f"  Model: {result['model_name']}")
            print(f"  Error: {result['error']}")
        
        return result
    except Exception as e:
        print(f"❌ Error: {e}")
        return None

def test_all_models():
    """Test all models at once"""
    print("\n" + "="*60)
    print("Testing: POST /api/models/test-all")
    print("="*60)
    
    try:
        response = requests.post(f"{BASE_URL}/api/models/test-all")
        response.raise_for_status()
        
        results = response.json()
        print(f"\n📊 Test Results Summary:")
        print("-" * 60)
        
        for result in results:
            status = "✅" if result['success'] else "❌"
            latency = f"{result['latency_ms']}ms" if result.get('latency_ms') else "N/A"
            print(f"{status} {result['model_name']:<20} | Latency: {latency}")
            if not result['success']:
                print(f"   Error: {result['error']}")
        
        return results
    except Exception as e:
        print(f"❌ Error: {e}")
        return []

def main():
    """Main test function"""
    print("\n" + "="*60)
    print("Company Brain - Model Connection Test")
    print("="*60)
    print(f"Backend URL: {BASE_URL}")
    print("Make sure the backend server is running!")
    
    # Step 1: Get available models
    models = test_available_models()
    
    if not models:
        print("\n❌ No models found or backend is not running!")
        print("Please start the backend server first:")
        print("  cd backend")
        print("  python -m uvicorn app.main:app --reload --port 8000")
        return
    
    # Step 2: Test all models at once
    test_all_models()
    
    # Step 3: Optionally test each model individually
    print("\n" + "="*60)
    print("Individual Model Tests")
    print("="*60)
    
    for model in models:
        test_single_model(model['name'])
    
    print("\n" + "="*60)
    print("Test Complete!")
    print("="*60)

if __name__ == "__main__":
    main()
