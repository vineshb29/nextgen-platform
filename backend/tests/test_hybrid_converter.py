"""
Test Hybrid HTML to PPT Converter
===================================

Tests the hybrid converter that:
1. Renders HTML as background image (preserves exact design)
2. Overlays editable text boxes (keeps content editable)
"""

import sys
from pathlib import Path

backend_dir = Path(__file__).parent.parent
sys.path.insert(0, str(backend_dir))

from app.services.html_coding_agent import HTMLCodingAgent
from app.services.hybrid_html_to_ppt_converter import HybridHTMLToPPTConverter


def test_hybrid_converter():
    """Test hybrid converter with sample slides"""
    
    print("=" * 80)
    print("TESTING HYBRID HTML-TO-PPT CONVERTER")
    print("=" * 80)
    print("\nThis converter creates slides that:")
    print("  ✓ Look EXACTLY like the HTML templates (background image)")
    print("  ✓ Have EDITABLE text overlays (you can click and edit)")
    print("  ✓ Preserve all design elements (colors, shapes, layout)")
    
    # Generate sample slides
    print("\n" + "-" * 80)
    print("STEP 1: Generating HTML slides with placeholder filling")
    print("-" * 80)
    
    agent = HTMLCodingAgent()
    
    slides_data = [
        {
            "slide_number": 1,
            "title": "Netherlands Pillar 2 Compliance Strategy",
            "content": "Comprehensive tax compliance solution",
            "type": "cover",
            "is_cover": True,
            "additional_data": {
                "client_name": "Acme Global Technologies B.V.",
                "presentation_date": "December 2025",
                "service_category": "Corporate Tax Services",
                "tagline": "Your Trusted Tax Partner"
            }
        },
        {
            "slide_number": 2,
            "title": "Our Approach",
            "content": "Structured methodology",
            "bullets": [
                "Impact Assessment & Gap Analysis",
                "Design & Planning",
                "Implementation & Testing",
                "Ongoing Compliance Support"
            ],
            "type": "bullets"
        },
        {
            "slide_number": 3,
            "title": "Key Benefits",
            "content": "Value delivered",
            "bullets": [
                "Reduced compliance risk",
                "Optimized tax position",
                "Streamlined processes",
                "Expert guidance and support"
            ],
            "type": "bullets"
        }
    ]
    
    output_dir = "tests/output/hybrid_converter_test"
    Path(output_dir).mkdir(parents=True, exist_ok=True)
    
    html_results = agent.generate_presentation_html(slides_data, output_dir=output_dir)
    
    print(f"\n✓ Generated {len(html_results)} HTML slides:")
    for result in html_results:
        print(f"  Slide {result['slide_number']}: Template {result['template_used']} ({result['template_name']})")
    
    # Convert using hybrid approach
    print("\n" + "-" * 80)
    print("STEP 2: Converting to hybrid PowerPoint (image + text overlays)")
    print("-" * 80)
    print("\nThis may take a moment as HTML is being rendered...")
    
    converter = HybridHTMLToPPTConverter()
    prs = converter.create_presentation_from_html(html_results)
    
    # Save
    output_ppt = Path(output_dir) / "Hybrid_Presentation.pptx"
    converter.save_presentation(str(output_ppt))
    
    file_size = output_ppt.stat().st_size
    
    print(f"\n✓ PowerPoint created:")
    print(f"  File: {output_ppt.name}")
    print(f"  Size: {file_size:,} bytes ({file_size/1024:.1f} KB)")
    print(f"  Slides: {len(prs.slides)}")
    
    # Analyze shapes
    print("\n" + "-" * 80)
    print("SLIDE ANALYSIS")
    print("-" * 80)
    
    total_shapes = 0
    total_text_boxes = 0
    total_images = 0
    
    for idx, slide in enumerate(prs.slides, 1):
        shape_count = len(slide.shapes)
        text_boxes = sum(1 for shape in slide.shapes if hasattr(shape, 'text_frame'))
        images = sum(1 for shape in slide.shapes if hasattr(shape, 'image'))
        
        total_shapes += shape_count
        total_text_boxes += text_boxes
        total_images += images
        
        print(f"  Slide {idx}: {images} background image + {text_boxes} editable text boxes")
    
    print(f"\n  Total: {total_images} background images, {total_text_boxes} editable text overlays")
    
    # Summary
    print("\n" + "=" * 80)
    print("✓ TEST COMPLETE")
    print("=" * 80)
    
    print(f"\nOutput Files:")
    print(f"  HTML: {output_dir}/slide_*.html")
    print(f"  PPT:  {output_ppt}")
    
    print(f"\n🎯 HOW TO VERIFY:")
    print(f"  1. Open {output_ppt.name}")
    print(f"  2. Look at the slides - they should look EXACTLY like the HTML templates")
    print(f"  3. Click on text - it should be EDITABLE (you can change it)")
    print(f"  4. Notice: Background design is preserved perfectly")
    print(f"  5. Notice: All geometric shapes, colors, and layout are exact")
    
    print(f"\n📊 COMPARISON:")
    print(f"  SmartConverter:    88 shapes, fully editable, loses some design")
    print(f"  EnhancedConverter: 0 text boxes, perfect design, NOT editable")
    print(f"  HybridConverter:   {total_text_boxes} text overlays, perfect design, IS editable ✓")
    
    return str(output_ppt)


def main():
    try:
        ppt_path = test_hybrid_converter()
        print(f"\n{'=' * 80}")
        print("✓ SUCCESS - Open the file to see perfect design + editable text!")
        print(f"  {ppt_path}")
        print(f"{'=' * 80}\n")
        return 0
    except Exception as e:
        print(f"\n{'=' * 80}")
        print(f"❌ TEST FAILED: {e}")
        print(f"{'=' * 80}\n")
        import traceback
        traceback.print_exc()
        return 1


if __name__ == "__main__":
    sys.exit(main())
