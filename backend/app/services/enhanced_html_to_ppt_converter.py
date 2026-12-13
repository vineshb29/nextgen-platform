"""
Enhanced HTML to PowerPoint Converter
Creates PowerPoint slides with HTML rendered as high-quality images
Preserves full HTML design, styling, and layout
"""

from pptx import Presentation
from pptx.util import Inches, Pt
from io import BytesIO
from typing import List, Dict, Optional
import logging

from app.services.html_to_image_converter import HTMLToImageConverter

logger = logging.getLogger(__name__)


class EnhancedHTMLToPPTConverter:
    """
    Converts HTML slides to PowerPoint by rendering HTML as images
    This preserves the full HTML design including:
    - Colors, gradients, and styling
    - Layout and positioning
    - Fonts and text effects
    - Geometric shapes and decorations
    """
    
    def __init__(self):
        self.html_renderer = HTMLToImageConverter()
    
    def create_presentation_from_html(
        self,
        html_slides: List[Dict],
        template_path: Optional[str] = None,
        slide_width: int = 1280,
        slide_height: int = 720
    ) -> Presentation:
        """
        Create PowerPoint presentation with HTML slides as images
        
        Args:
            html_slides: List of dicts with 'html', 'slide_number', etc.
            template_path: Optional PowerPoint template
            slide_width: Width in pixels (default 1280 for 16:9)
            slide_height: Height in pixels (default 720 for 16:9)
        
        Returns:
            Presentation object with HTML slides as image backgrounds
        """
        logger.info(f"Creating presentation from {len(html_slides)} HTML slides")
        
        # Create presentation
        if template_path:
            prs = Presentation(template_path)
        else:
            prs = Presentation()
            # Set slide size to match HTML (16:9 widescreen)
            prs.slide_width = Inches(13.333)   # 1280px = 13.333 inches
            prs.slide_height = Inches(7.5)     # 720px = 7.5 inches
        
        # Render HTML slides to images
        logger.info("Rendering HTML slides to images...")
        slide_images = self.html_renderer.render_multiple_html_slides(
            html_slides,
            width=slide_width,
            height=slide_height
        )
        
        # Create PowerPoint slides with images
        logger.info("Creating PowerPoint slides...")
        for idx, (html_slide, img_bytes) in enumerate(zip(html_slides, slide_images), 1):
            logger.info(f"Adding slide {idx} to presentation")
            
            # Add blank slide
            blank_layout = prs.slide_layouts[6]  # Blank layout
            slide = prs.slides.add_slide(blank_layout)
            
            # Add image as background (full slide)
            img_stream = BytesIO(img_bytes)
            left = Inches(0)
            top = Inches(0)
            width = prs.slide_width
            height = prs.slide_height
            
            pic = slide.shapes.add_picture(
                img_stream,
                left,
                top,
                width=width,
                height=height
            )
            
            # Send image to back (so any added shapes appear on top)
            slide.shapes._spTree.remove(pic._element)
            slide.shapes._spTree.insert(2, pic._element)
        
        logger.info(f"Successfully created presentation with {len(prs.slides)} slides")
        return prs
    
    def create_presentation_with_metadata(
        self,
        html_slides: List[Dict],
        title: str = "Presentation",
        author: str = "Company",
        subject: str = ""
    ) -> Presentation:
        """
        Create presentation with metadata
        """
        prs = self.create_presentation_from_html(html_slides)
        
        # Set presentation metadata
        core_props = prs.core_properties
        core_props.title = title
        core_props.author = author
        core_props.subject = subject
        
        return prs


def compare_converters():
    """
    Compare old text-extraction converter vs new image-based converter
    """
    print("=" * 80)
    print("HTML TO POWERPOINT CONVERTER COMPARISON")
    print("=" * 80)
    
    print("\n📊 OLD CONVERTER (html_to_ppt_converter.py)")
    print("   ❌ Extracts text only (titles, bullets, paragraphs)")
    print("   ❌ Loses HTML styling, colors, layout")
    print("   ❌ Creates basic PowerPoint shapes")
    print("   ✅ No external dependencies")
    print("   ✅ Fast rendering")
    
    print("\n🎨 NEW CONVERTER (enhanced_html_to_ppt_converter.py)")
    print("   ✅ Preserves full HTML design as images")
    print("   ✅ Keeps all styling, colors, gradients")
    print("   ✅ Maintains exact layout and positioning")
    print("   ✅ Shows geometric shapes and decorations")
    print("   ⚠️  Requires playwright or imgkit")
    print("   ⚠️  Slower rendering (browser-based)")
    
    print("\n" + "=" * 80)
    print("RECOMMENDATION: Use new converter for production")
    print("=" * 80 + "\n")


if __name__ == "__main__":
    compare_converters()
