"""
Test the chat endpoint with file attachments.
"""
import requests

BASE_URL = "http://localhost:8000/api"

def test_chat_with_attachment():
    """Test sending a message with a document attachment."""
    print("\n" + "=" * 70)
    print("Testing Chat with Document Attachment")
    print("=" * 70)
    
    # Read the sample document
    with open('tests/test_document_sample.txt', 'r', encoding='utf-8') as f:
        document_content = f.read()
    
    print(f"\nDocument loaded: {len(document_content)} characters")
    
    # Create the request payload
    payload = {
        "message": "Based on the attached document, what are the main tax optimization opportunities for this client?",
        "history": [],
        "attachments": [document_content],
        "domain": None,
        "override": None,
        "persona": None,
        "route_meta": {}
    }
    
    print("\nSending request with attachment...")
    
    try:
        response = requests.post(
            f"{BASE_URL}/chat",
            json=payload,
            headers={"Content-Type": "application/json"},
            timeout=60
        )
        
        print(f"Status Code: {response.status_code}")
        
        if response.status_code == 200:
            data = response.json()
            print(f"\n✓ SUCCESS!")
            print(f"\nDomain: {data.get('domain')}")
            print(f"\nAttachments processed: {len(data.get('attachments_text', '')) > 0}")
            print(f"\nAnswer (first 300 chars):")
            print("-" * 70)
            print(data.get('answer', '')[:300] + "...")
            print("-" * 70)
        else:
            print(f"\n✗ FAILED: {response.status_code}")
            print(f"Response: {response.text[:500]}")
    
    except requests.exceptions.Timeout:
        print("\n! Request timed out (LLM may still be processing)")
    except Exception as e:
        print(f"\n✗ Error: {e}")
    
    print("\n" + "=" * 70)

if __name__ == "__main__":
    test_chat_with_attachment()
