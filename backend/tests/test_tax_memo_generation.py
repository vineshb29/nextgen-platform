"""
Test Tax Memo Generation
Tests for the tax memo generation service
"""

import sys
from pathlib import Path

# Add backend to path
backend_path = Path(__file__).parent.parent
sys.path.insert(0, str(backend_path))

from app.services.tax_memo_generator import generate_tax_memo_from_conversation


def test_basic_tax_memo_generation():
    """Test basic tax memo generation with sample conversation"""
    
    print("=" * 60)
    print("TAX MEMO GENERATION TEST")
    print("=" * 60)
    print()
    
    # Sample conversation about Dutch dividend WHT
    chat_history = [
        {
            "role": "user",
            "content": "We have a Dutch BV (Acme Netherlands BV) that wants to pay dividends to its Luxembourg parent company (Acme Luxembourg SA). What are the withholding tax implications?"
        },
        {
            "role": "assistant",
            "content": """Under the Dutch conditional withholding tax regime (Wet bronbelasting 2021), dividends paid to a Luxembourg parent may be subject to withholding tax if certain conditions are met. 

The key considerations are:

1. **EU Parent-Subsidiary Directive**: As Luxembourg is an EU member state, the EU Parent-Subsidiary Directive (2011/96/EU) may provide relief from WHT if:
   - The parent holds at least 5% of shares
   - The holding period requirement is met (minimum 1 year)
   - The parent is subject to tax in Luxembourg without exemption
   - Anti-abuse provisions are satisfied

2. **Conditional WHT Rules**: The Netherlands applies conditional WHT on dividends to:
   - Low-tax jurisdictions (effective rate < 9%)
   - Jurisdictions on the EU non-cooperative list
   - Entities in abusive situations

3. **Documentation Requirements**:
   - Certificate of tax residence from Luxembourg
   - Proof of beneficial ownership
   - Substance documentation
   - Declaration of EU Parent-Subsidiary status

The standard Dutch dividend WHT rate is 15%, but with proper documentation and qualification under the EU Directive, this should be reduced to 0%."""
        },
        {
            "role": "user",
            "content": "What specific documentation do we need to prepare, and what are the deadlines?"
        },
        {
            "role": "assistant",
            "content": """Here's what you need to prepare:

**Documentation Required:**

1. **Certificate of Tax Residence (TRC)**
   - Issued by Luxembourg tax authorities
   - Must be dated within current or prior year
   - Should confirm tax residency and liability to tax
   - Deadline: Before dividend payment

2. **Participation Declaration**
   - Form for EU Parent-Subsidiary Directive
   - Confirms 5%+ shareholding
   - Confirms one-year holding period (or commitment to hold)
   - Deadline: Before dividend payment

3. **Substance Documentation**
   - Luxembourg company's financial statements
   - Proof of office, staff, and decision-making
   - Board meeting minutes
   - Bank accounts and operational activities
   - Keep on file (may be requested by Dutch tax authority)

4. **Beneficial Ownership Declaration**
   - Ultimate beneficial owner details
   - Confirmation that Luxembourg entity is beneficial owner
   - Organizational chart
   - Deadline: Before dividend payment

**Key Deadlines:**

- Documentation must be complete BEFORE dividend payment is made
- If withholding tax is applied in error, refund claim must be filed within 3 years
- Annual compliance: File Dutch corporate tax return by July 1 following fiscal year end

**Recommendation:**
Start preparing documentation at least 6-8 weeks before planned dividend payment to allow time for obtaining certificates from Luxembourg authorities."""
        },
    ]
    
    print("Sample conversation loaded (3 messages about Dutch dividend WHT)")
    print()
    print("Generating tax memorandum...")
    print()
    
    try:
        # Generate the memo
        memo = generate_tax_memo_from_conversation(
            client_name="Acme Netherlands BV",
            subject_line="Dutch Dividend Withholding Tax - Payment to Luxembourg Parent",
            chat_history=chat_history,
            context_json="",  # In production, this would include knowledge base results
            focus_jurisdictions=["Netherlands", "Luxembourg"],
            focus_tax_types=["Withholding Tax"],
        )
        
        # Save to file
        output_file = Path(__file__).parent / "test_output_tax_memo.md"
        with open(output_file, "w", encoding="utf-8") as f:
            f.write(memo)
        
        print("✅ SUCCESS! Tax memo generated")
        print()
        print(f"📄 Memo saved to: {output_file}")
        print()
        print("=" * 60)
        print("MEMO PREVIEW (first 1000 characters):")
        print("=" * 60)
        print(memo[:1000])
        print()
        print("... [truncated] ...")
        print()
        print("=" * 60)
        print(f"📖 Open {output_file} to see the full memo")
        print("=" * 60)
        
        return True
        
    except Exception as e:
        print("❌ ERROR!")
        print(f"Failed to generate memo: {e}")
        print()
        print("Troubleshooting steps:")
        print("1. Ensure all dependencies are installed: pip install -r requirements.txt")
        print("2. Check that your LLM client is configured (API keys, etc.)")
        print("3. Verify all template files exist in app/prompts/")
        print()
        import traceback
        traceback.print_exc()
        
        return False


def test_memo_with_minimal_conversation():
    """Test memo generation with minimal conversation"""
    
    print("\n" + "=" * 60)
    print("MINIMAL CONVERSATION TEST")
    print("=" * 60)
    
    chat_history = [
        {
            "role": "user",
            "content": "What are the VAT registration requirements in Germany?"
        },
        {
            "role": "assistant",
            "content": "In Germany, businesses must register for VAT if they exceed EUR 22,000 in annual turnover. Registration is done through the local tax office (Finanzamt)."
        },
    ]
    
    try:
        memo = generate_tax_memo_from_conversation(
            client_name="Test Client",
            subject_line="German VAT Registration",
            chat_history=chat_history,
            context_json="",
            focus_jurisdictions=["Germany"],
        )
        
        print("✅ Minimal conversation memo generated successfully")
        print(f"Memo length: {len(memo)} characters")
        return True
        
    except Exception as e:
        print(f"❌ Failed: {e}")
        return False


if __name__ == "__main__":
    print("\n🧪 Running Tax Memo Generation Tests\n")
    
    # Run tests
    test1 = test_basic_tax_memo_generation()
    test2 = test_memo_with_minimal_conversation()
    
    print("\n" + "=" * 60)
    print("TEST SUMMARY")
    print("=" * 60)
    print(f"Basic Tax Memo: {'✅ PASSED' if test1 else '❌ FAILED'}")
    print(f"Minimal Conversation: {'✅ PASSED' if test2 else '❌ FAILED'}")
    print("=" * 60)
