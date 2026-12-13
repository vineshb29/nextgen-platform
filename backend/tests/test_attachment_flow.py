"""
Complete test of attachment flow from frontend to backend
"""
import requests
import json

BASE_URL = "http://localhost:8000/api"

def test_full_attachment_flow():
    """Test the complete attachment flow"""
    print("\n" + "=" * 80)
    print("TESTING COMPLETE ATTACHMENT FLOW")
    print("=" * 80)
    
    # Sample document content
    document_content = """
    Tax Advisory Document - Test
    
    Client: Test Corporation B.V.
    Date: November 5, 2025
    
    Summary:
    - Corporate Income Tax: €100,000
    - VAT Liability: €50,000
    - Withholding Tax: €10,000
    
    Key Points:
    1. Company operates in Netherlands and Belgium
    2. Transfer pricing review recommended
    3. R&D tax credits may be applicable
    
    Question: What tax optimization strategies should we consider?
    """
    
    print(f"\n1. Document content prepared ({len(document_content)} chars)")
    
    # Test payload
    payload = {
        "message": "Based on the attached document, what are the main tax considerations?",
        "history": [],
        "attachments": [document_content],
        "domain": None,
        "override": None,
        "persona": None,
        "route_meta": {}
    }
    
    print(f"\n2. Payload created:")
    print(f"   - Message: {payload['message'][:50]}...")
    print(f"   - Attachments: {len(payload['attachments'])}")
    print(f"   - Attachment[0] length: {len(payload['attachments'][0])} chars")
    
    print(f"\n3. Sending POST request to {BASE_URL}/chat...")
    
    try:
        response = requests.post(
            f"{BASE_URL}/chat",
            json=payload,
            headers={"Content-Type": "application/json"},
            timeout=60
        )
        
        print(f"\n4. Response received:")
        print(f"   - Status code: {response.status_code}")
        
        if response.status_code == 200:
            data = response.json()
            
            print(f"\n5. Response data:")
            print(f"   - Domain: {data.get('domain')}")
            print(f"   - Attachments text length: {len(data.get('attachments_text', ''))}")
            print(f"   - Answer length: {len(data.get('answer', ''))}")
            
            if data.get('attachments_text'):
                print(f"\n6. ✅ Attachments were processed!")
                print(f"   Attachments text preview:")
                print(f"   {data.get('attachments_text')[:200]}...")
            else:
                print(f"\n6. ❌ Attachments were NOT processed")
                print(f"   attachments_text is empty or None")
            
            print(f"\n7. LLM Response preview:")
            print(f"   {'-' * 70}")
            print(f"   {data.get('answer', '')[:300]}...")
            print(f"   {'-' * 70}")
            
            # Check if LLM referenced the document
            answer = data.get('answer', '').lower()
            if any(keyword in answer for keyword in ['document', 'attached', 'tax advisory', 'test corporation']):
                print(f"\n8. ✅ LLM appears to reference the document!")
            else:
                print(f"\n8. ⚠️  LLM may not have used the document content")
                
        else:
            print(f"\n❌ ERROR: {response.status_code}")
            print(f"Response: {response.text[:500]}")
    
    except requests.exceptions.Timeout:
        print(f"\n⏱️  Request timed out (LLM may be slow)")
    except Exception as e:
        print(f"\n❌ Error: {e}")
    
    print("\n" + "=" * 80)

if __name__ == "__main__":
    test_full_attachment_flow()
