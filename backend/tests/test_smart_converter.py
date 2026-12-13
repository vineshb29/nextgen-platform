"""
Test Smart HTML to PPT Converter
==================================

Tests the new SmartHTMLToPPTConverter that recreates HTML design
as editable PowerPoint shapes
"""

import sys
from pathlib import Path

# Add backend to path
backend_dir = Path(__file__).parent.parent
sys.path.insert(0, str(backend_dir))

from app.services.smart_html_to_ppt_converter import SmartHTMLToPPTConverter
from app.services.html_coding_agent import HTMLCodingAgent


def test_convert_filled_html():
    """Test converting filled HTML to editable PowerPoint"""
    print("\n=== Testing SmartHTMLToPPTConverter ===\n")
    
    # Generate sample slides with filled HTML
    agent = HTMLCodingAgent()
    
    slides_data = [
        {
            "slide_number": 1,
            "title": "Netherlands Pillar 2 Compliance Strategy",
            "content": "Comprehensive tax compliance solution for multinational corporations",
            "type": "cover",
            "is_cover": True,
            "additional_data": {
                "client_name": "Global Tech Corporation",
                "presentation_date": "March 15, 2025"
            }
        },
        {
            "slide_number": 2,
            "title": "Our Approach",
            "content": "Structured methodology for compliance",
            "bullets": [
                "Impact Assessment & Gap Analysis",
                "Implementation Planning",
                "System Integration",
                "Ongoing Monitoring & Support"
            ],
            "type": "bullets"
        },
        {
            "slide_number": 3,
            "title": "Key Benefits",
            "content": "Value delivered to clients",
            "bullets": [
                "Reduced compliance risk",
                "Optimized tax position",
                "Streamlined processes",
                "Expert guidance"
            ],
            "type": "bullets"
        }
    ]
    
    print("Step 1: Generating HTML slides with placeholder filling...")
    output_dir = "tests/output/smart_converter_test"
    Path(output_dir).mkdir(parents=True, exist_ok=True)
    
    html_results = agent.generate_presentation_html(slides_data, output_dir=output_dir)
    
    print(f"✓ Generated {len(html_results)} HTML slides")
    for result in html_results:
        print(f"  Slide {result['slide_number']}: {result['template_name']} (template {result['template_used']})")
        print(f"    HTML saved: {result.get('html_path')}")
        print(f"    Placeholders filled: {result['placeholders_filled']}")
    
    # Convert to PowerPoint
    print("\nStep 2: Converting HTML to editable PowerPoint...")
    
    converter = SmartHTMLToPPTConverter()
    prs = converter.create_presentation_from_html(html_results)
    
    # Save presentation
    output_ppt = Path(output_dir) / "Smart_Converted_Presentation.pptx"
    converter.save_presentation(str(output_ppt))
    
    print(f"\n✓ PowerPoint created: {output_ppt}")
    print(f"  Total slides: {len(prs.slides)}")
    print(f"  File size: {output_ppt.stat().st_size:,} bytes")
    
    # Count shapes in each slide to verify content was recreated
    print("\nSlide shape analysis:")
    for idx, slide in enumerate(prs.slides, 1):
        shape_count = len(slide.shapes)
        text_shapes = sum(1 for shape in slide.shapes if hasattr(shape, 'text_frame'))
        print(f"  Slide {idx}: {shape_count} total shapes, {text_shapes} text boxes (editable)")
    
    print("\n" + "=" * 60)
    print("✓ TEST COMPLETE")
    print("=" * 60)
    print(f"\nOutput files:")
    print(f"  HTML files: {output_dir}/")
    print(f"  PowerPoint: {output_ppt}")
    print("\nWhat to verify:")
    print("  1. Open PowerPoint file in PowerPoint/LibreOffice")
    print("  2. Check if text is editable (click and edit)")
    print("  3. Verify Company colors are present (blue, green, gray)")
    print("  4. Check if shapes are present (circles, rectangles)")
    print("  5. Compare with original HTML files")
    
    return str(output_ppt)


def main():
    try:
        ppt_path = test_convert_filled_html()
        print(f"\n✓ Success! Open the file to verify:")
        print(f"  {ppt_path}")
        return 0
    except Exception as e:
        print(f"\n❌ TEST FAILED: {e}")
        import traceback
        traceback.print_exc()
        return 1


if __name__ == "__main__":
    sys.exit(main())
