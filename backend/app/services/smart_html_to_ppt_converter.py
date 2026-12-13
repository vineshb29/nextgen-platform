"""
Smart HTML to PowerPoint Converter
===================================

Parses HTML/CSS from filled templates and recreates the design as editable
PowerPoint shapes. This preserves visual design while keeping content editable.

Features:
- Extracts colors, fonts, sizes from HTML/CSS
- Recreates geometric shapes (circles, rectangles) as PPT shapes
- Positions elements using CSS layout information
- Preserves Company branding colors
- Converts text with styling to editable text boxes
- Handles icons, bullets, and formatted content
"""

from pptx import Presentation
from pptx.util import Inches, Pt
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.enum.shapes import MSO_SHAPE
from pptx.dml.color import RGBColor
from bs4 import BeautifulSoup
import re
from typing import List, Dict, Optional, Tuple
import logging
from pathlib import Path

logger = logging.getLogger(__name__)


class CSSParser:
    """Parse CSS styles and extract design properties"""
    
    # Company Brand Colors
    COMPANY_COLORS = {
        '#2A8FBD': RGBColor(42, 143, 189),    # Primary Blue
        '#3F8F5A': RGBColor(63, 143, 90),    # Primary Green
        '#8A8F94': RGBColor(138, 143, 148),  # Primary Gray
        '#FFFFFF': RGBColor(255, 255, 255),  # White
        '#000000': RGBColor(0, 0, 0),        # Black
        '#404040': RGBColor(64, 64, 64),     # Dark Gray
    }
    
    @staticmethod
    def parse_color(color_str: str) -> Optional[RGBColor]:
        """Parse color string (hex, rgb, color name) to RGBColor"""
        if not color_str:
            return None
        
        color_str = color_str.strip().upper()
        
        # Check Company brand colors first
        if color_str in CSSParser.COMPANY_COLORS:
            return CSSParser.COMPANY_COLORS[color_str]
        
        # Parse hex color (#RGB or #RRGGBB)
        hex_match = re.match(r'#([0-9A-F]{3}|[0-9A-F]{6})', color_str)
        if hex_match:
            hex_code = hex_match.group(1)
            if len(hex_code) == 3:
                # Convert #RGB to #RRGGBB
                hex_code = ''.join([c*2 for c in hex_code])
            r, g, b = int(hex_code[0:2], 16), int(hex_code[2:4], 16), int(hex_code[4:6], 16)
            return RGBColor(r, g, b)
        
        # Parse rgb(r, g, b)
        rgb_match = re.match(r'RGB\s*\(\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)\s*\)', color_str)
        if rgb_match:
            r, g, b = map(int, rgb_match.groups())
            return RGBColor(r, g, b)
        
        # Named colors
        named_colors = {
            'WHITE': RGBColor(255, 255, 255),
            'BLACK': RGBColor(0, 0, 0),
            'BLUE': RGBColor(42, 143, 189),
            'GREEN': RGBColor(63, 143, 90),
            'GRAY': RGBColor(138, 143, 148),
            'GREY': RGBColor(138, 143, 148),
        }
        return named_colors.get(color_str)
    
    @staticmethod
    def parse_size(size_str: str, parent_size: float = 1280) -> float:
        """Parse size string (px, %, rem, em) to points"""
        if not size_str:
            return 0
        
        size_str = size_str.strip().lower()
        
        # Parse pixels
        px_match = re.match(r'([\d.]+)px', size_str)
        if px_match:
            return float(px_match.group(1))
        
        # Parse percentage
        pct_match = re.match(r'([\d.]+)%', size_str)
        if pct_match:
            return (float(pct_match.group(1)) / 100) * parent_size
        
        # Parse rem/em (assume 16px base)
        rem_match = re.match(r'([\d.]+)(rem|em)', size_str)
        if rem_match:
            return float(rem_match.group(1)) * 16
        
        # Plain number
        try:
            return float(size_str)
        except:
            return 0
    
    @staticmethod
    def extract_classes(element) -> List[str]:
        """Extract class list from HTML element"""
        classes = element.get('class', [])
        return classes if isinstance(classes, list) else classes.split()
    
    @staticmethod
    def has_class(element, class_name: str) -> bool:
        """Check if element has a specific class"""
        classes = CSSParser.extract_classes(element)
        return class_name in classes or any(class_name in c for c in classes)


class LayoutEngine:
    """Calculate element positions from HTML/CSS layout"""
    
    # Slide dimensions
    SLIDE_WIDTH = 1280
    SLIDE_HEIGHT = 720
    
    # Convert to PowerPoint inches (1280px = 13.333")
    PX_TO_INCHES = 13.333 / 1280
    
    @staticmethod
    def px_to_inches(px: float) -> float:
        """Convert pixels to inches for PowerPoint"""
        return px * LayoutEngine.PX_TO_INCHES
    
    @staticmethod
    def parse_position(element, parent_bounds: Dict = None) -> Dict:
        """
        Parse element position from CSS
        Returns: {left, top, width, height} in pixels
        """
        style = element.get('style', '')
        classes = CSSParser.extract_classes(element)
        
        position = {
            'left': 0,
            'top': 0,
            'width': 100,
            'height': 50
        }
        
        # Parse inline styles
        for style_part in style.split(';'):
            if ':' in style_part:
                key, value = style_part.split(':', 1)
                key = key.strip().lower()
                value = value.strip()
                
                if key == 'left':
                    position['left'] = CSSParser.parse_size(value)
                elif key == 'right':
                    # Calculate left from right
                    right_px = CSSParser.parse_size(value)
                    position['left'] = LayoutEngine.SLIDE_WIDTH - right_px - position['width']
                elif key == 'top':
                    position['top'] = CSSParser.parse_size(value)
                elif key == 'bottom':
                    bottom_px = CSSParser.parse_size(value)
                    position['bottom'] = bottom_px
                elif key == 'width':
                    position['width'] = CSSParser.parse_size(value)
                elif key == 'height':
                    position['height'] = CSSParser.parse_size(value)
        
        # Handle negative positions
        if position['left'] < 0:
            position['left'] = 0
        if position['top'] < 0:
            position['top'] = 0
        if 'bottom' in position and position.get('bottom', 0) < 0:
            # Position from bottom
            position['top'] = LayoutEngine.SLIDE_HEIGHT - position.get('bottom', 0) - position['height']
        
        return position


class ShapeCreator:
    """Create PowerPoint shapes from HTML elements"""
    
    def __init__(self, slide):
        self.slide = slide
        self.shape_counter = 0
    
    def create_rectangle(
        self, 
        left: float, 
        top: float, 
        width: float, 
        height: float,
        fill_color: Optional[RGBColor] = None,
        border_color: Optional[RGBColor] = None,
        opacity: float = 1.0,
        rounded: bool = False
    ):
        """Create a rectangle shape"""
        # Convert to inches
        left_in = LayoutEngine.px_to_inches(left)
        top_in = LayoutEngine.px_to_inches(top)
        width_in = LayoutEngine.px_to_inches(width)
        height_in = LayoutEngine.px_to_inches(height)
        
        # Skip if dimensions are invalid
        if width_in <= 0 or height_in <= 0:
            return None
        
        try:
            # Create shape (oval if rounded, rectangle otherwise)
            if rounded:
                shape = self.slide.shapes.add_shape(
                    MSO_SHAPE.OVAL,
                    Inches(left_in),
                    Inches(top_in),
                    Inches(width_in),
                    Inches(height_in)
                )
            else:
                shape = self.slide.shapes.add_shape(
                    MSO_SHAPE.ROUNDED_RECTANGLE,
                    Inches(left_in),
                    Inches(top_in),
                    Inches(width_in),
                    Inches(height_in)
                )
            
            # Set fill color
            if fill_color:
                shape.fill.solid()
                shape.fill.fore_color.rgb = fill_color
                # Apply opacity (0.0 to 1.0)
                if opacity < 1.0:
                    shape.fill.transparency = 1.0 - opacity
            else:
                shape.fill.background()
            
            # Set border
            if border_color:
                shape.line.color.rgb = border_color
            else:
                shape.line.fill.background()
            
            self.shape_counter += 1
            return shape
        
        except Exception as e:
            logger.warning(f"Failed to create rectangle: {e}")
            return None
    
    def create_textbox(
        self,
        left: float,
        top: float,
        width: float,
        height: float,
        text: str,
        font_size: int = 16,
        font_color: Optional[RGBColor] = None,
        bold: bool = False,
        alignment: str = 'left',
        bg_color: Optional[RGBColor] = None
    ):
        """Create a text box"""
        # Convert to inches
        left_in = LayoutEngine.px_to_inches(left)
        top_in = LayoutEngine.px_to_inches(top)
        width_in = LayoutEngine.px_to_inches(width)
        height_in = LayoutEngine.px_to_inches(height)
        
        # Skip if dimensions are invalid
        if width_in <= 0 or height_in <= 0:
            return None
        
        try:
            textbox = self.slide.shapes.add_textbox(
                Inches(left_in),
                Inches(top_in),
                Inches(width_in),
                Inches(height_in)
            )
            
            text_frame = textbox.text_frame
            text_frame.text = text
            text_frame.word_wrap = True
            
            # Set text properties
            paragraph = text_frame.paragraphs[0]
            paragraph.font.size = Pt(font_size)
            
            if font_color:
                paragraph.font.color.rgb = font_color
            
            paragraph.font.bold = bold
            
            # Set alignment
            if alignment == 'center':
                paragraph.alignment = PP_ALIGN.CENTER
            elif alignment == 'right':
                paragraph.alignment = PP_ALIGN.RIGHT
            else:
                paragraph.alignment = PP_ALIGN.LEFT
            
            # Set background color
            if bg_color:
                textbox.fill.solid()
                textbox.fill.fore_color.rgb = bg_color
            else:
                textbox.fill.background()
            
            # Remove border
            textbox.line.fill.background()
            
            self.shape_counter += 1
            return textbox
        
        except Exception as e:
            logger.warning(f"Failed to create textbox: {e}")
            return None


class SmartHTMLToPPTConverter:
    """
    Smart HTML to PowerPoint converter that preserves visual design
    while keeping content editable
    """
    
    def __init__(self):
        self.prs = None
    
    def create_presentation_from_html(
        self,
        html_slides: List[Dict],
        template_path: Optional[str] = None
    ) -> Presentation:
        """
        Create PowerPoint presentation from HTML slides
        
        Args:
            html_slides: List of dicts with html, template_used, etc.
            template_path: Optional path to PowerPoint template
        
        Returns:
            Presentation object
        """
        logger.info(f"Converting {len(html_slides)} HTML slides to editable PowerPoint")
        
        # Create presentation
        if template_path and Path(template_path).exists():
            self.prs = Presentation(template_path)
        else:
            self.prs = Presentation()
            # Set slide size to match HTML (1280x720 = 16:9)
            self.prs.slide_width = Inches(13.333)
            self.prs.slide_height = Inches(7.5)
        
        # Convert each HTML slide
        for idx, html_slide_data in enumerate(html_slides):
            logger.info(f"Converting slide {idx + 1} (template {html_slide_data.get('template_used')})")
            
            try:
                self._convert_slide(html_slide_data)
            except Exception as e:
                logger.error(f"Error converting slide {idx + 1}: {e}", exc_info=True)
                # Create a blank slide as fallback
                self._create_fallback_slide(html_slide_data)
        
        logger.info(f"Successfully created presentation with {len(self.prs.slides)} slides")
        return self.prs
    
    def _convert_slide(self, html_slide_data: Dict):
        """Convert a single HTML slide to PowerPoint"""
        html = html_slide_data.get('html', '')
        soup = BeautifulSoup(html, 'html.parser')
        
        # Create blank slide
        slide_layout = self.prs.slide_layouts[6]  # Blank layout
        slide = self.prs.slides.add_slide(slide_layout)
        
        # Create shape creator
        creator = ShapeCreator(slide)
        
        # Parse slide structure
        slide_div = soup.find('div', class_=re.compile(r'slide'))
        
        if not slide_div:
            logger.warning("No slide div found, creating fallback")
            self._create_fallback_slide(html_slide_data)
            return
        
        # Set slide background color
        bg_color = self._extract_bg_color(slide_div)
        if bg_color:
            background = slide.background
            fill = background.fill
            fill.solid()
            fill.fore_color.rgb = bg_color
        
        # Process geometric shapes (decorative circles/rectangles)
        self._process_geometric_shapes(soup, creator)
        
        # Process main content
        self._process_header(soup, creator)
        self._process_main_content(soup, creator)
        self._process_footer(soup, creator)
    
    def _extract_bg_color(self, element) -> Optional[RGBColor]:
        """Extract background color from element"""
        classes = CSSParser.extract_classes(element)
        
        # Check for bg-* classes
        for cls in classes:
            if cls.startswith('bg-'):
                color_name = cls.replace('bg-', '')
                if color_name == 'white':
                    return RGBColor(255, 255, 255)
                elif 'blue' in color_name:
                    return RGBColor(42, 143, 189)
                elif 'green' in color_name:
                    return RGBColor(63, 143, 90)
                elif 'gray' in color_name or 'grey' in color_name:
                    return RGBColor(138, 143, 148)
        
        return RGBColor(255, 255, 255)  # Default white
    
    def _process_geometric_shapes(self, soup: BeautifulSoup, creator: ShapeCreator):
        """Process decorative geometric shapes"""
        shapes = soup.find_all('div', class_='geometric-shape')
        
        for shape in shapes:
            position = LayoutEngine.parse_position(shape)
            
            # Extract color from classes
            fill_color = None
            classes = CSSParser.extract_classes(shape)
            for cls in classes:
                if cls.startswith('bg-company-'):
                    color_name = cls.replace('bg-company-', '')
                    if color_name == 'blue':
                        fill_color = RGBColor(42, 143, 189)
                    elif color_name == 'green':
                        fill_color = RGBColor(63, 143, 90)
                    elif color_name == 'gray':
                        fill_color = RGBColor(138, 143, 148)
            
            # Get opacity
            style = shape.get('style', '')
            opacity = 0.1  # Default from CSS
            opacity_match = re.search(r'opacity:\s*([\d.]+)', style)
            if opacity_match:
                opacity = float(opacity_match.group(1))
            
            # Create circle (geometric shapes are rounded)
            creator.create_rectangle(
                position['left'],
                position['top'],
                position['width'],
                position['height'],
                fill_color=fill_color,
                opacity=opacity,
                rounded=True
            )
    
    def _process_header(self, soup: BeautifulSoup, creator: ShapeCreator):
        """Process header section - handles different template layouts"""
        header = soup.find('header') or soup.find('div', class_=re.compile(r'header|top-bar'))
        
        # Also check for title in main content area if no header
        if not header:
            # Some templates have title directly in slide
            title_area = soup.find('div', class_=re.compile(r'py-10|px-16'))
            if title_area:
                h1 = title_area.find('h1')
                if h1:
                    text = h1.get_text(strip=True)
                    if text:
                        # Create title at top
                        creator.create_textbox(
                            left=100,
                            top=50,
                            width=1000,
                            height=80,
                            text=text,
                            font_size=36,
                            font_color=RGBColor(64, 64, 64),
                            bold=True
                        )
                        
                        # Add decorative line
                        creator.create_rectangle(
                            left=100,
                            top=135,
                            width=100,
                            height=4,
                            fill_color=RGBColor(42, 143, 189)
                        )
            return
        
        # Find Company logo/text
        logo_text = header.find(class_=re.compile(r'company-blue|font-bold|logo'))
        if logo_text:
            text = logo_text.get_text(strip=True)
            if text and len(text) < 30:  # Reasonable logo text
                # Place in top-right corner
                creator.create_textbox(
                    left=1050,
                    top=30,
                    width=200,
                    height=50,
                    text=text,
                    font_size=22,
                    font_color=RGBColor(42, 143, 189),
                    bold=True,
                    alignment='right'
                )
    
    def _process_main_content(self, soup: BeautifulSoup, creator: ShapeCreator):
        """Process main content area - works with any template structure"""
        # Try to find main content area
        main = soup.find('main') or soup.find('div', class_=re.compile(r'flex-grow|main-content'))
        
        # If no main area, search the entire slide
        if not main:
            main = soup.find('div', class_='slide')
        
        if not main:
            return
        
        current_y = 150  # Start below header
        
        # Process service category badge
        badge = main.find('span', class_=re.compile(r'bg-company-blue|rounded-full'))
        if badge:
            text = badge.get_text(strip=True)
            if text and len(text) < 50:  # Reasonable badge text
                # Create colored badge
                badge_width = min(len(text) * 10 + 40, 400)
                badge_left = (1280 - badge_width) / 2
                
                creator.create_rectangle(
                    left=badge_left,
                    top=current_y,
                    width=badge_width,
                    height=35,
                    fill_color=RGBColor(42, 143, 189),
                    rounded=True
                )
                
                creator.create_textbox(
                    left=badge_left,
                    top=current_y + 5,
                    width=badge_width,
                    height=30,
                    text=text,
                    font_size=14,
                    font_color=RGBColor(255, 255, 255),
                    bold=True,
                    alignment='center'
                )
                
                current_y += 60
        
        # Process main title (h1 or first h2/h3)
        title = main.find('h1') or main.find('h2') or main.find('h3')
        if title:
            text = title.get_text(strip=True)
            if text and len(text) < 200:  # Reasonable title length
                creator.create_textbox(
                    left=100,
                    top=current_y,
                    width=1080,
                    height=100,
                    text=text,
                    font_size=42,
                    font_color=RGBColor(42, 143, 189),
                    bold=True,
                    alignment='center'
                )
                current_y += 120
        
        # Process decorative line
        line_div = main.find('div', class_=re.compile(r'bg-company-blue.*h-1|bg-blue.*h-1'))
        if line_div:
            creator.create_rectangle(
                left=580,
                top=current_y,
                width=120,
                height=4,
                fill_color=RGBColor(42, 143, 189)
            )
            current_y += 30
        
        # Process subtitle (second h2 or h3, or first p)
        subtitle_candidates = main.find_all(['h2', 'h3', 'p'])
        subtitle_text = None
        for candidate in subtitle_candidates[:3]:
            candidate_text = candidate.get_text(strip=True)
            # Skip if it's the main title
            if title and candidate_text == title.get_text(strip=True):
                continue
            # Use first reasonable subtitle
            if candidate_text and 10 < len(candidate_text) < 150:
                subtitle_text = candidate_text
                break
        
        if subtitle_text:
            creator.create_textbox(
                left=200,
                top=current_y,
                width=880,
                height=60,
                text=subtitle_text,
                font_size=20,
                font_color=RGBColor(138, 143, 148),
                alignment='center'
            )
            current_y += 80
        
        # Process bullet points or list items
        bullets = main.find_all('li')
        if bullets:
            bullet_y = current_y + 20
            for bullet in bullets[:8]:  # Max 8 bullets to fit on slide
                text = bullet.get_text(strip=True)
                # Clean up bullet text (remove icons, extra spaces)
                text = re.sub(r'\s+', ' ', text)
                if text and len(text) > 3 and len(text) < 300:
                    creator.create_textbox(
                        left=150,
                        top=bullet_y,
                        width=980,
                        height=45,
                        text=f"• {text}",
                        font_size=16,
                        font_color=RGBColor(64, 64, 64)
                    )
                    bullet_y += 50
        
        # If no bullets found, look for agenda items or other content divs
        elif not bullets:
            content_divs = main.find_all('div', class_=re.compile(r'agenda-item|content-item|item'))
            if content_divs:
                item_y = current_y + 20
                for content_div in content_divs[:6]:
                    # Extract text from the div
                    heading = content_div.find(['h3', 'h4', 'strong'])
                    description = content_div.find('p')
                    
                    if heading:
                        heading_text = heading.get_text(strip=True)
                        if heading_text:
                            creator.create_textbox(
                                left=150,
                                top=item_y,
                                width=980,
                                height=35,
                                text=f"• {heading_text}",
                                font_size=18,
                                font_color=RGBColor(42, 143, 189),
                                bold=True
                            )
                            item_y += 40
                    
                    if description:
                        desc_text = description.get_text(strip=True)
                        if desc_text and len(desc_text) < 200:
                            creator.create_textbox(
                                left=180,
                                top=item_y,
                                width=950,
                                height=30,
                                text=desc_text,
                                font_size=14,
                                font_color=RGBColor(138, 143, 148)
                            )
                            item_y += 35
                    
                    item_y += 15  # Space between items
    
    def _process_footer(self, soup: BeautifulSoup, creator: ShapeCreator):
        """Process footer section"""
        footer = soup.find('footer')
        if not footer:
            return
        
        # Extract footer text elements
        footer_texts = footer.find_all('div', class_='text-sm')
        
        if len(footer_texts) >= 2:
            # Left text (client name)
            left_text = footer_texts[0].get_text(strip=True)
            if left_text:
                creator.create_textbox(
                    left=50,
                    top=660,
                    width=400,
                    height=40,
                    text=left_text,
                    font_size=14,
                    font_color=RGBColor(138, 143, 148)
                )
            
            # Right text (date)
            right_text = footer_texts[1].get_text(strip=True)
            if right_text:
                creator.create_textbox(
                    left=880,
                    top=660,
                    width=350,
                    height=40,
                    text=right_text,
                    font_size=14,
                    font_color=RGBColor(138, 143, 148),
                    alignment='right'
                )
    
    def _create_fallback_slide(self, html_slide_data: Dict):
        """Create a simple fallback slide if parsing fails"""
        slide_layout = self.prs.slide_layouts[1]  # Title and content
        slide = self.prs.slides.add_slide(slide_layout)
        
        title = slide.shapes.title
        if title:
            title.text = "Slide Content"
            title.text_frame.paragraphs[0].font.color.rgb = RGBColor(42, 143, 189)
        
        # Add a note about the conversion issue
        if len(slide.placeholders) > 1:
            body = slide.placeholders[1]
            body.text = "HTML content could not be fully converted. Please check the original HTML file."
    
    def save_presentation(self, output_path: str):
        """Save presentation to file"""
        if self.prs:
            self.prs.save(output_path)
            logger.info(f"Presentation saved to {output_path}")
        else:
            raise ValueError("No presentation created yet")
