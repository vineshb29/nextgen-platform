"""
Test Tax Memo DOCX Template Rendering
Verifies compiling and rendering markdown into a project-owned Word document template.
"""

import sys
from pathlib import Path

# Add backend to path
backend_path = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(backend_path))

from app.tax_velocity.services.tax_memo_generator import generate_tax_memo_docx_from_markdown


def test_docx_template_rendering():
    """Test generating a DOCX from markdown using the secure project-owned template."""
    print("Testing DOCX generation and template rendering...")
    
    # Simple markdown string containing lists, tables, bold text, and headers
    sample_markdown = """# EXECUTIVE SUMMARY
Acme Netherlands BV is paying a dividend of EUR 1,500,000 to Acme Luxembourg SA. 

## KEY RECOMMENDATIONS
* Prepare a **Certificate of Tax Residence (TRC)** for the Luxembourg parent.
* Start preparations at least **6-8 weeks** in advance.

## APPLICABLE TAX RULES
| Statute / Provision | Jurisdiction | Standard Rate | Reduced Rate |
| :--- | :--- | :--- | :--- |
| Wet bronbelasting 2021 | Netherlands | 15% | 0% |
| Luxembourg Tax Code | Luxembourg | N/A | N/A |

### DETAILED ANALYSIS
The Dutch participation exemption conditions must be fully satisfied. Specifically:
1. The Luxembourg entity must hold at least **5%** of the nominal paid-up capital of the Dutch BV.
2. The Luxembourg entity must satisfy substance requirements to prevent abuse under **Wet bronbelasting 2021**.

### NEXT STEPS
* [ ] Verify Luxembourg substance requirements by 2026-05-15.
* [ ] Request the TRC by 2026-05-20.
"""

    output_path = Path(__file__).parent / "test_tax_memo_output.docx"
    
    # Delete previous output if it exists
    if output_path.exists():
        output_path.unlink()
        
    try:
        # Render the document using the secure template
        docx_buf = generate_tax_memo_docx_from_markdown(
            memo_markdown=sample_markdown,
            recipient_name="John Doe (CFO)",
            consultant_name="Tax Advisory Team",
            subject_line="Acme BV Dividend Distribution",
            memo_date="2026-05-07"
        )
        
        # Write bytes to disk
        output_path.write_bytes(docx_buf.getvalue())
        
        # Verify document creation and size
        assert output_path.exists()
        assert output_path.stat().st_size > 50000  # Should be substantial as it includes the template overhead
        
        print(f"✅ DOCX rendering test passed! Output size: {output_path.stat().st_size} bytes.")
        print(f"📄 Output saved to: {output_path}")
        return True
    except Exception as e:
        print(f"❌ DOCX rendering test failed: {e}")
        import traceback
        traceback.print_exc()
        return False


if __name__ == "__main__":
    print("\n🧪 Running Tax Memo DOCX Template Rendering Tests\n")
    success = test_docx_template_rendering()
    print("\n" + "=" * 60)
    print(f"RESULT: {'✅ PASSED' if success else '❌ FAILED'}")
    print("=" * 60)
