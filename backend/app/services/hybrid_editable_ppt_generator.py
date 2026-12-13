"""
Hybrid Editable PPT Generator
==============================

Combines beautiful HTML-rendered backgrounds with editable text overlays.

Strategy:
1. Render HTML slide as a high-fidelity background image (preserves all visual effects)
2. Parse slide data to get content (title, bullets, etc.)
3. Add transparent editable text boxes at fixed positions on top of the image
4. Text boxes are positioned to align with the image text

Result: Users see beautiful slides AND can edit the text directly.
"""

import io
import tempfile
import logging
from typing import List, Dict, Optional
from pathlib import Path
from datetime import datetime

from pptx import Presentation
from pptx.util import Inches, Pt
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.dml.color import RGBColor
try:
    from playwright.sync_api import sync_playwright
except ImportError:
    sync_playwright = None

from PIL import Image

logger = logging.getLogger(__name__)


class HybridEditablePPTGenerator:
    """
    Generates PowerPoint with:
    - Beautiful HTML-rendered backgrounds
    - Editable text overlays at fixed positions
    """
    
    # Brand colors
    COLOR_DARK_BLUE = RGBColor(27, 42, 74)
    COLOR_WHITE = RGBColor(255, 255, 255)
    COLOR_COMPANY_BLUE = RGBColor(42, 143, 189)
    
    # Fixed positions for text overlays (in inches) - based on 1.html template structure
    # These positions align with where text appears in the HTML templates
    COVER_POSITIONS = {
        "title": {"left": 0.5, "top": 2.0, "width": 9.0, "height": 1.2, "font_size": 42, "bold": True},
        "subtitle": {"left": 0.5, "top": 3.3, "width": 9.0, "height": 0.7, "font_size": 16, "bold": False},
    }
    
    CONTENT_POSITIONS = {
        "title": {"left": 0.5, "top": 0.4, "width": 10.0, "height": 0.7, "font_size": 28, "bold": True},
        "body": {"left": 0.5, "top": 1.5, "width": 12.0, "height": 5.0, "font_size": 14, "bold": False},
    }
    
    def __init__(self):
        self.prs = None
        self.playwright = None
        self.browser = None
        
    def generate(
        self,
        html_slides: List[Dict],
        slides_data: List[Dict],
        client_name: str = "Client"
    ) -> io.BytesIO:
        """
        Generate hybrid PowerPoint with HTML backgrounds and editable text.
        
        Args:
            html_slides: List of dicts with 'html' key containing rendered HTML
            slides_data: List of dicts with slide content (title, bullets, content, type)
            client_name: Client name for branding
            
        Returns:
            BytesIO buffer containing the PPTX file
        """
        logger.info(f"Generating hybrid editable PPTX with {len(html_slides)} slides")
        print(f"[HybridEditablePPTGenerator] Starting generation with {len(html_slides)} slides")
        
        # Create presentation
        self.prs = Presentation()
        self.prs.slide_width = Inches(13.333)
        self.prs.slide_height = Inches(7.5)
        
        self.prs.slide_height = Inches(7.5)
        
        # Start Playwright for rendering
        if sync_playwright is None:
            raise ImportError("Playwright is not installed. Please install it to use this feature.")
            
        self.playwright = sync_playwright().start()
        self.browser = self.playwright.chromium.launch(headless=True)
        context = self.browser.new_context(
            viewport={'width': 1280, 'height': 720},
            device_scale_factor=2  # 2x resolution
        )
        
        try:
            for idx, (html_slide, slide_data) in enumerate(zip(html_slides, slides_data)):
                print(f"[HybridEditablePPTGenerator] Processing slide {idx + 1}...")
                self._create_hybrid_slide(context, html_slide, slide_data, idx)
                
        finally:
            context.close()
            self.browser.close()
            self.playwright.stop()
        
        # Save to buffer
        output = io.BytesIO()
        self.prs.save(output)
        output.seek(0)
        
        print(f"[HybridEditablePPTGenerator] Generated PPTX with {len(self.prs.slides)} slides")
        return output
    
    def _create_hybrid_slide(self, context, html_slide: Dict, slide_data: Dict, idx: int):
        """Create a single hybrid slide with background + editable text"""
        
        # 1. Create blank slide
        slide_layout = self.prs.slide_layouts[6]  # Blank
        slide = self.prs.slides.add_slide(slide_layout)
        
        # Remove any placeholders
        for shape in list(slide.placeholders):
            try:
                slide.shapes._spTree.remove(shape._element)
            except:
                pass
        
        # 2. Render HTML to image
        html_content = html_slide.get("html", "")
        if html_content:
            png_bytes = self._render_html_to_png(context, html_content)
            
            # Save to temp file and add as background
            with tempfile.NamedTemporaryFile(suffix='.png', delete=False) as tmp:
                Image.open(io.BytesIO(png_bytes)).save(tmp.name, 'PNG')
                tmp_path = tmp.name
            
            try:
                pic = slide.shapes.add_picture(
                    tmp_path,
                    Inches(0), Inches(0),
                    width=Inches(13.333), height=Inches(7.5)
                )
                # Move to back
                slide.shapes._spTree.remove(pic._element)
                slide.shapes._spTree.insert(2, pic._element)
            finally:
                Path(tmp_path).unlink(missing_ok=True)
        else:
            # No HTML - just set dark blue background
            slide.background.fill.solid()
            slide.background.fill.fore_color.rgb = self.COLOR_DARK_BLUE
        
        # 3. Add editable text overlays
        is_cover = (idx == 0)
        self._add_text_overlays(slide, slide_data, is_cover)
    
    def _render_html_to_png(self, context, html_content: str) -> bytes:
        """Render HTML to PNG using Playwright"""
        page = context.new_page()
        try:
            page.set_content(html_content, wait_until="networkidle")
            page.wait_for_timeout(300)
            return page.screenshot(
                type='png',
                full_page=False,
                clip={'x': 0, 'y': 0, 'width': 1280, 'height': 720}
            )
        finally:
            page.close()
    
    def _add_text_overlays(self, slide, slide_data: Dict, is_cover: bool):
        """Add editable transparent text boxes on top of the image"""
        
        title = slide_data.get("title", "")
        content = slide_data.get("content", "")
        bullets = slide_data.get("bullets", [])
        
        if is_cover:
            positions = self.COVER_POSITIONS
        else:
            positions = self.CONTENT_POSITIONS
        
        # Title overlay
        if title:
            pos = positions["title"]
            self._add_editable_textbox(
                slide, title,
                pos["left"], pos["top"], pos["width"], pos["height"],
                pos["font_size"], pos["bold"],
                color=self.COLOR_WHITE
            )
        
        # Content/Body overlay
        body_pos = positions.get("body") or positions.get("subtitle")
        if body_pos:
            # Combine content and bullets
            body_text = content
            if bullets:
                bullet_text = "\n".join([f"• {b}" for b in bullets])
                body_text = f"{content}\n\n{bullet_text}" if content else bullet_text
            
            if body_text:
                self._add_editable_textbox(
                    slide, body_text,
                    body_pos["left"], body_pos["top"], body_pos["width"], body_pos["height"],
                    body_pos["font_size"], body_pos["bold"],
                    color=self.COLOR_WHITE
                )
    
    def _add_editable_textbox(
        self, slide, text: str,
        left: float, top: float, width: float, height: float,
        font_size: int, bold: bool,
        color: RGBColor = None
    ):
        """Add an editable text box with semi-transparent background for visibility"""
        from pptx.enum.shapes import MSO_SHAPE
        
        # Add a semi-transparent background panel first (so text is clearly visible)
        bg_panel = slide.shapes.add_shape(
            MSO_SHAPE.ROUNDED_RECTANGLE,
            Inches(left), Inches(top),
            Inches(width), Inches(height)
        )
        bg_panel.fill.solid()
        bg_panel.fill.fore_color.rgb = RGBColor(27, 42, 74)  # Dark blue
        bg_panel.fill.transparency = 0.3  # 30% transparent - visible but see-through
        bg_panel.line.fill.background()  # No border
        
        # Add the text box on top
        textbox = slide.shapes.add_textbox(
            Inches(left + 0.1), Inches(top + 0.1),
            Inches(width - 0.2), Inches(height - 0.2)
        )
        
        tf = textbox.text_frame
        tf.word_wrap = True
        tf.auto_size = None
        
        # Set text
        p = tf.paragraphs[0]
        p.text = text
        p.font.size = Pt(font_size)
        p.font.bold = bold
        p.font.name = "Arial"
        if color:
            p.font.color.rgb = color
        
        print(f"[DEBUG] Added editable text box: '{text[:30]}...' at ({left}, {top})")
