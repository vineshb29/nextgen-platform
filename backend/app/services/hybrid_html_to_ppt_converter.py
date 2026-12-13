"""
Hybrid HTML to PowerPoint Converter
====================================

This converter provides the best of both worlds:
1. Renders HTML template as background image to preserve exact design
2. Overlays editable text boxes on top of the image
3. Result: Beautiful slides that look exactly like HTML templates, with editable text

This solves the problem where SmartHTMLToPPTConverter loses design fidelity.
"""

from pptx import Presentation
from pptx.util import Inches, Pt
from pptx.enum.text import PP_ALIGN
from pptx.dml.color import RGBColor
from bs4 import BeautifulSoup
from playwright.sync_api import sync_playwright
from PIL import Image
import re
import io
import logging
from typing import List, Dict, Optional, Tuple
from pathlib import Path
import tempfile

logger = logging.getLogger(__name__)


class TextPosition:
    """Represents the position and styling of text in the HTML"""
    def __init__(self, text: str, left: float, top: float, width: float, height: float,
                 font_size: int = 16, color: str = "#000000", bold: bool = False,
                 alignment: str = "left"):
        self.text = text
        self.left = left
        self.top = top
        self.width = width
        self.height = height
        self.font_size = font_size
        self.color = color
        self.bold = bold
        self.alignment = alignment


class HTMLRenderer:
    """Renders HTML to PNG using Playwright"""
    
    def __init__(self):
        self.playwright = None
        self.browser = None
        self.context = None
    
    def __enter__(self):
        self.playwright = sync_playwright().start()
        self.browser = self.playwright.chromium.launch(headless=True)
        self.context = self.browser.new_context(
            viewport={'width': 1280, 'height': 720},
            device_scale_factor=2  # 2x resolution for clarity
        )
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        if self.context:
            self.context.close()
        if self.browser:
            self.browser.close()
        if self.playwright:
            self.playwright.stop()
    
    def render_html_to_png(self, html_content: str) -> bytes:
        """Render HTML to PNG bytes"""
        page = self.context.new_page()
        
        try:
            # Load HTML
            page.set_content(html_content, wait_until="networkidle")
            
            # Wait for any animations to settle
            page.wait_for_timeout(500)
            
            # Take screenshot
            screenshot_bytes = page.screenshot(
                type='png',
                full_page=False,
                clip={'x': 0, 'y': 0, 'width': 1280, 'height': 720}
            )
            
            return screenshot_bytes
        
        finally:
            page.close()


class TextExtractor:
    """Extracts text positions from HTML for overlay"""
    
    @staticmethod
    def extract_text_positions(soup: BeautifulSoup) -> List[TextPosition]:
        """
        Extract ALL text elements that should be editable
        Returns list of TextPosition objects
        """
        positions = []
        
        # Extract ALL h1 titles
        for h1 in soup.find_all('h1'):
            text = h1.get_text(strip=True)
            if text and not text.startswith('[') and len(text) > 1:
                # Estimate position based on common template layouts
                positions.append(TextPosition(
                    text=text,
                    left=100,
                    top=200,
                    width=1080,
                    height=100,
                    font_size=44,
                    color="#404040",
                    bold=True,
                    alignment="left"
                ))
        
        # Extract ALL h2 subtitles
        for h2 in soup.find_all('h2'):
            text = h2.get_text(strip=True)
            if text and not text.startswith('[') and len(text) > 1:
                positions.append(TextPosition(
                    text=text,
                    left=200,
                    top=350,
                    width=880,
                    height=80,
                    font_size=28,
                    color="#8A8F94",
                    bold=True,
                    alignment="center"
                ))
        
        # Extract ALL h3 headings (agenda items, section titles)
        h3_top = 180
        for idx, h3 in enumerate(soup.find_all('h3')[:10]):
            text = h3.get_text(strip=True)
            if text and not text.startswith('[') and len(text) > 1:
                positions.append(TextPosition(
                    text=text,
                    left=200,
                    top=h3_top + (idx * 70),
                    width=900,
                    height=40,
                    font_size=22,
                    color="#2A8FBD",
                    bold=True,
                    alignment="left"
                ))
        
        # Extract ALL paragraphs
        para_top = 220
        for idx, p in enumerate(soup.find_all('p')[:15]):
            text = p.get_text(strip=True)
            text = re.sub(r'\s+', ' ', text)  # Clean whitespace
            if text and not text.startswith('[') and len(text) > 2:
                positions.append(TextPosition(
                    text=text,
                    left=200,
                    top=para_top + (idx * 45),
                    width=900,
                    height=40,
                    font_size=16,
                    color="#666666",
                    alignment="left"
                ))
        
        # Extract bullet points (li)
        bullet_top = 200
        for idx, bullet in enumerate(soup.find_all('li')[:12]):  # Max 12 bullets
            text = bullet.get_text(strip=True)
            text = re.sub(r'\s+', ' ', text)  # Clean whitespace
            if text and len(text) > 3 and not text.startswith('['):
                positions.append(TextPosition(
                    text=f"• {text}",
                    left=150,
                    top=bullet_top + (idx * 50),
                    width=1000,
                    height=45,
                    font_size=18,
                    color="#404040",
                    alignment="left"
                ))
        
        # Extract footer text
        footer = soup.find('footer')
        if footer:
            footer_texts = footer.find_all('div')
            for idx, div in enumerate(footer_texts[:2]):
                text = div.get_text(strip=True)
                if text and not text.startswith('['):
                    positions.append(TextPosition(
                        text=text,
                        left=50 if idx == 0 else 880,
                        top=660,
                        width=400 if idx == 0 else 350,
                        height=40,
                        font_size=14,
                        color="#8A8F94",
                        alignment="left" if idx == 0 else "right"
                    ))
        
        return positions


class HybridHTMLToPPTConverter:
    """
    Hybrid converter that combines background image with editable text overlays
    """
    
    def __init__(self):
        self.prs = None

    def _strip_existing_slides(self):
        """Remove any pre-existing slides from a loaded template."""
        if not self.prs or len(self.prs.slides) == 0:
            return
        while len(self.prs.slides) > 0:
            slide_id = self.prs.slides._sldIdLst[0]
            rel_id = slide_id.rId
            self.prs.part.drop_rel(rel_id)
            self.prs.slides._sldIdLst.remove(slide_id)
    
    def create_presentation_from_html(
        self,
        html_slides: List[Dict],
        template_path: Optional[str] = None
    ) -> Presentation:
        """
        Create PowerPoint presentation with HTML backgrounds and editable text
        
        Args:
            html_slides: List of dicts with html, template_used, etc.
            template_path: Optional path to PowerPoint template
        
        Returns:
            Presentation object
        """
        logger.info(f"Converting {len(html_slides)} HTML slides to hybrid PowerPoint")
        
        # Create presentation
        if template_path and Path(template_path).exists():
            self.prs = Presentation(template_path)
        else:
            self.prs = Presentation()
            self.prs.slide_width = Inches(13.333)
            self.prs.slide_height = Inches(7.5)

        # Remove any template/default slides to avoid visible placeholders
        self._strip_existing_slides()
        
        # Use Playwright to render HTML
        with HTMLRenderer() as renderer:
            for idx, html_slide_data in enumerate(html_slides):
                logger.info(f"Converting slide {idx + 1} (template {html_slide_data.get('template_used')})")
                
                try:
                    self._convert_slide(html_slide_data, renderer)
                except Exception as e:
                    logger.error(f"Error converting slide {idx + 1}: {e}", exc_info=True)
                    # Create fallback slide
                    self._create_fallback_slide(html_slide_data)
        
        logger.info(f"Successfully created presentation with {len(self.prs.slides)} slides")
        return self.prs
    
    def _convert_slide(self, html_slide_data: Dict, renderer: HTMLRenderer):
        """Convert a single HTML slide to PowerPoint with background only (no overlapping text)"""
        html = html_slide_data.get('html', '')
        
        # Create blank slide
        slide_layout = self.prs.slide_layouts[6]  # Blank layout
        slide = self.prs.slides.add_slide(slide_layout)
        
        # Render filled HTML to image as background
        logger.debug(f"Rendering filled HTML to background image...")
        png_bytes = renderer.render_html_to_png(html)
        
        # Convert PNG to PIL Image
        img = Image.open(io.BytesIO(png_bytes))
        
        # Save to temporary file
        with tempfile.NamedTemporaryFile(suffix='.png', delete=False) as tmp_file:
            img.save(tmp_file.name, 'PNG')
            tmp_path = tmp_file.name
        
        try:
            # Add as background image (full slide)
            left = Inches(0)
            top = Inches(0)
            width = Inches(13.333)
            height = Inches(7.5)
            
            pic = slide.shapes.add_picture(
                tmp_path,
                left,
                top,
                width=width,
                height=height
            )
            
            # Move picture to back
            slide.shapes._spTree.remove(pic._element)
            slide.shapes._spTree.insert(2, pic._element)
            
        finally:
            # Clean up temp file
            Path(tmp_path).unlink(missing_ok=True)
        
        # NOTE: We don't add text overlays anymore to avoid duplication
        # The filled HTML is rendered as a high-quality image background
        # Users can still add text boxes manually if needed
    
    def _add_text_overlay(self, slide, text_pos: TextPosition):
        """Add an editable text box overlay on top of the background"""
        # Convert pixels to inches
        left_in = text_pos.left / 1280 * 13.333
        top_in = text_pos.top / 720 * 7.5
        width_in = text_pos.width / 1280 * 13.333
        height_in = text_pos.height / 720 * 7.5
        
        try:
            # Create transparent textbox
            textbox = slide.shapes.add_textbox(
                Inches(left_in),
                Inches(top_in),
                Inches(width_in),
                Inches(height_in)
            )
            
            # Make background transparent so background image shows through
            textbox.fill.background()
            textbox.line.fill.background()
            
            # Set text
            text_frame = textbox.text_frame
            text_frame.text = text_pos.text
            text_frame.word_wrap = True
            text_frame.margin_left = Pt(0)
            text_frame.margin_right = Pt(0)
            text_frame.margin_top = Pt(0)
            text_frame.margin_bottom = Pt(0)
            
            # Style paragraph
            paragraph = text_frame.paragraphs[0]
            paragraph.font.size = Pt(text_pos.font_size)
            paragraph.font.bold = text_pos.bold
            
            # Set color
            color = text_pos.color.lstrip('#')
            if len(color) == 6:
                r, g, b = int(color[0:2], 16), int(color[2:4], 16), int(color[4:6], 16)
                paragraph.font.color.rgb = RGBColor(r, g, b)
            
            # Set alignment
            if text_pos.alignment == 'center':
                paragraph.alignment = PP_ALIGN.CENTER
            elif text_pos.alignment == 'right':
                paragraph.alignment = PP_ALIGN.RIGHT
            else:
                paragraph.alignment = PP_ALIGN.LEFT
            
        except Exception as e:
            logger.warning(f"Failed to add text overlay: {e}")
    
    def _create_fallback_slide(self, html_slide_data: Dict):
        """Create a simple fallback slide if rendering fails"""
        slide_layout = self.prs.slide_layouts[1]
        slide = self.prs.slides.add_slide(slide_layout)
        
        title = slide.shapes.title
        if title:
            title.text = "Slide Content"
            title.text_frame.paragraphs[0].font.color.rgb = RGBColor(42, 143, 189)
        
        if len(slide.placeholders) > 1:
            body = slide.placeholders[1]
            body.text = "HTML rendering failed. Please check the HTML file."
    
    def save_presentation(self, output_path: str):
        """Save presentation to file"""
        if self.prs:
            self.prs.save(output_path)
            logger.info(f"Presentation saved to {output_path}")
        else:
            raise ValueError("No presentation created yet")
