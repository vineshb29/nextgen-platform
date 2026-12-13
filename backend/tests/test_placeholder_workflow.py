"""
Test Placeholder-Filling Workflow
===================================

Tests the complete workflow:
1. Select template
2. Map content to placeholders
3. Fill placeholders in template
4. Save filled HTML files
5. (Future) Convert HTML to PPT
"""

import sys
import os
from pathlib import Path

# Add backend to path
backend_dir = Path(__file__).parent.parent
sys.path.insert(0, str(backend_dir))

from app.services.html_template_filler import HTMLTemplateFiller
from app.services.html_coding_agent import HTMLCodingAgent


def test_placeholder_extraction():
    """Test extracting placeholders from templates"""
    print("\n=== Test 1: Extract Placeholders ===")
    
    filler = HTMLTemplateFiller()
    
    # Test template 1 (cover slide)
    placeholders = filler.get_template_placeholders(1)
    print(f"Template 1 placeholders: {placeholders}")
    
    assert len(placeholders) > 0, "Should find placeholders in template 1"
    assert "TITLE HERE" in placeholders or "CLIENT NAME" in placeholders
    
    print("✓ Placeholder extraction works")


def test_fill_single_template():
    """Test filling a single template"""
    print("\n=== Test 2: Fill Single Template ===")
    
    filler = HTMLTemplateFiller()
    
    replacements = {
        "TITLE HERE": "Netherlands Pillar 2 Compliance",
        "CLIENT NAME": "Acme Corporation",
        "SERVICE CATEGORY": "Corporate Tax Services",
        "TAGLINE HERE": "Your Trusted Tax Partner",
        "BUSINESS DOMAIN": "International Tax",
        "PRESENTATION DATE": "March 2025"
    }
    
    # Create output directory
    output_dir = Path("tests/output/filled_html")
    output_dir.mkdir(parents=True, exist_ok=True)
    
    output_path = str(output_dir / "slide_01_test.html")
    
    filled_html = filler.fill_template(
        template_num=1,
        replacements=replacements,
        output_path=output_path
    )
    
    # Verify placeholders were replaced
    assert "Netherlands Pillar 2 Compliance" in filled_html
    assert "Acme Corporation" in filled_html
    assert "[TITLE HERE]" not in filled_html  # Should be replaced
    
    # Verify file was saved
    assert Path(output_path).exists(), f"HTML file should be saved at {output_path}"
    
    print(f"✓ Template filled and saved to {output_path}")
    print(f"  File size: {Path(output_path).stat().st_size} bytes")


def test_html_coding_agent_with_filler():
    """Test HTMLCodingAgent using HTMLTemplateFiller"""
    print("\n=== Test 3: HTML Coding Agent with Filler ===")
    
    agent = HTMLCodingAgent()
    
    slide_data = {
        "slide_number": 1,
        "title": "Netherlands Pillar 2 Compliance Strategy",
        "content": "Comprehensive tax compliance solution for multinational corporations operating in the Netherlands under new global minimum tax rules.",
        "type": "cover",
        "is_cover": True,
        "additional_data": {
            "client_name": "Global Tech Corp",
            "presentation_date": "March 15, 2025"
        }
    }
    
    # Create output directory
    output_dir = "tests/output/agent_filled"
    Path(output_dir).mkdir(parents=True, exist_ok=True)
    
    result = agent.generate_slide_html(slide_data, output_dir=output_dir)
    
    # Verify result structure
    assert "html" in result, "Should return HTML content"
    assert "html_path" in result, "Should return file path"
    assert "template_used" in result, "Should return template number"
    assert result["template_used"] == 1, "Should select cover template for cover slide"
    
    # Verify file was created
    if result["html_path"]:
        assert Path(result["html_path"]).exists(), f"HTML file should exist at {result['html_path']}"
        print(f"✓ HTML file saved at: {result['html_path']}")
        print(f"  Template used: {result['template_used']} ({result['template_name']})")
        print(f"  Placeholders filled: {result['placeholders_filled']}")
        print(f"  File size: {Path(result['html_path']).stat().st_size} bytes")
    else:
        print("⚠ No output_dir specified, file not saved")


def test_multiple_slides():
    """Test generating multiple filled HTML slides"""
    print("\n=== Test 4: Multiple Slides ===")
    
    agent = HTMLCodingAgent()
    
    slides_data = [
        {
            "slide_number": 1,
            "title": "Pillar 2 Compliance",
            "content": "Global minimum tax compliance",
            "type": "cover",
            "is_cover": True,
            "additional_data": {"client_name": "Test Corp"}
        },
        {
            "slide_number": 2,
            "title": "Agenda",
            "content": "Overview of our approach",
            "bullets": [
                "Understanding Pillar 2",
                "Impact Assessment",
                "Implementation Strategy",
                "Ongoing Compliance"
            ],
            "type": "bullets"
        },
        {
            "slide_number": 3,
            "title": "Key Challenges",
            "content": "Main compliance challenges",
            "bullets": [
                "Complex calculations",
                "Data requirements",
                "System integration"
            ],
            "type": "bullets"
        }
    ]
    
    output_dir = "tests/output/multiple_slides"
    Path(output_dir).mkdir(parents=True, exist_ok=True)
    
    results = agent.generate_presentation_html(slides_data, output_dir=output_dir)
    
    assert len(results) == 3, "Should generate 3 slides"
    
    for idx, result in enumerate(results):
        print(f"\nSlide {idx + 1}:")
        print(f"  Template: {result['template_used']} ({result['template_name']})")
        print(f"  HTML path: {result.get('html_path')}")
        print(f"  Placeholders filled: {result['placeholders_filled']}")
        
        if result.get('html_path'):
            assert Path(result['html_path']).exists()
            file_size = Path(result['html_path']).stat().st_size
            print(f"  File size: {file_size} bytes")
    
    print("\n✓ Multiple slides generated successfully")


def main():
    """Run all tests"""
    print("=" * 60)
    print("Testing Placeholder-Filling Workflow")
    print("=" * 60)
    
    try:
        test_placeholder_extraction()
        test_fill_single_template()
        test_html_coding_agent_with_filler()
        test_multiple_slides()
        
        print("\n" + "=" * 60)
        print("✓ ALL TESTS PASSED")
        print("=" * 60)
        print("\nNext steps:")
        print("1. ✓ Placeholder extraction works")
        print("2. ✓ Template filling works")
        print("3. ✓ HTML files are saved")
        print("4. ⚠ Need HTML→PPT converter (NOT images, NOT text-only)")
        print("\nCheck tests/output/ for generated HTML files")
        
    except Exception as e:
        print(f"\n❌ TEST FAILED: {e}")
        import traceback
        traceback.print_exc()
        return 1
    
    return 0


if __name__ == "__main__":
    sys.exit(main())
