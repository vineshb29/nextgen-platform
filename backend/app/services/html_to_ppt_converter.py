"""
HTML to PowerPoint Converter
Converts HTML slides to PowerPoint format using python-pptx
"""

from pptx import Presentation
from pptx.util import Inches, Pt
from pptx.enum.text import PP_ALIGN
from pptx.dml.color import RGBColor
from bs4 import BeautifulSoup
import re
from typing import List, Dict, Optional
import logging

logger = logging.getLogger(__name__)


class HTMLToPPTConverter:
    """
    Converts HTML slides to PowerPoint presentations
    Extracts content from HTML and uses PPTGenerator for layout
    """
    
    # Company Brand Colors (matching templates)
    COLORS = {
        'blue': RGBColor(42, 143, 189),      # #2A8FBD
        'green': RGBColor(63, 143, 90),     # #3F8F5A
        'gray': RGBColor(138, 143, 148),    # #8A8F94
        'dark_gray': RGBColor(64, 64, 64),  # #404040
        'white': RGBColor(255, 255, 255),
        'black': RGBColor(0, 0, 0)
    }
    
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
        logger.info(f"Converting {len(html_slides)} HTML slides to PowerPoint")
        
        # Create or load presentation
        if template_path:
            self.prs = Presentation(template_path)
        else:
            self.prs = Presentation()
            # Set slide size to widescreen (16:9)
            self.prs.slide_width = Inches(13.333)
            self.prs.slide_height = Inches(7.5)
        
        # Convert each HTML slide
        for idx, html_slide_data in enumerate(html_slides):
            logger.info(f"Converting slide {idx + 1} (template {html_slide_data.get('template_used')})")
            
            # Extract content from HTML
            slide_content = self._extract_content_from_html(html_slide_data['html'])
            
            # Create slide based on content
            self._create_slide_from_content(
                slide_content,
                html_slide_data.get('template_used'),
                html_slide_data.get('original_type')
            )
        
        logger.info(f"Successfully created presentation with {len(self.prs.slides)} slides")
        return self.prs
    
    def _extract_content_from_html(self, html: str) -> Dict:
        """
        Parse HTML and extract structured content
        
        Returns dict with:
        - title: Main heading
        - subtitle: Secondary heading
        - paragraphs: List of text paragraphs
        - bullets: List of bullet points
        - tables: List of table data
        - images: List of image sources
        """
        soup = BeautifulSoup(html, 'html.parser')
        
        content = {
            'title': '',
            'subtitle': '',
            'paragraphs': [],
            'bullets': [],
            'tables': [],
            'images': [],
            'stats': []
        }
        
        # Extract title (h1, h2)
        h1 = soup.find('h1')
        if h1:
            content['title'] = h1.get_text(strip=True)
        else:
            h2 = soup.find('h2')
            if h2:
                content['title'] = h2.get_text(strip=True)
        
        # Extract subtitle (second h2 or h3)
        h3_tags = soup.find_all('h3')
        if h3_tags:
            content['subtitle'] = h3_tags[0].get_text(strip=True)
        
        # Extract paragraphs
        for p in soup.find_all('p'):
            text = p.get_text(strip=True)
            if text and len(text) > 10:  # Skip very short paragraphs
                content['paragraphs'].append(text)
        
        # Extract bullet points (li tags)
        for li in soup.find_all('li'):
            text = li.get_text(strip=True)
            if text:
                content['bullets'].append(text)
        
        # Extract tables
        for table in soup.find_all('table'):
            table_data = []
            for row in table.find_all('tr'):
                row_data = [cell.get_text(strip=True) for cell in row.find_all(['td', 'th'])]
                if row_data:
                    table_data.append(row_data)
            if table_data:
                content['tables'].append(table_data)
        
        # Extract divs with specific classes (stats, cards, etc.)
        for div in soup.find_all('div', class_=re.compile(r'stat|metric|number|value')):
            stat_text = div.get_text(strip=True)
            if stat_text:
                content['stats'].append(stat_text)
        
        # Extract images
        for img in soup.find_all('img'):
            src = img.get('src')
            alt = img.get('alt', '')
            if src:
                content['images'].append({'src': src, 'alt': alt})
        
        return content
    
    def _create_slide_from_content(
        self, 
        content: Dict, 
        template_num: int,
        original_type: str
    ):
        """
        Create PowerPoint slide from extracted HTML content
        """
        # Determine slide layout based on content
        if template_num == 1:  # Cover slide
            self._create_cover_slide(content)
        elif template_num in [2, 12, 14]:  # Agenda slides
            self._create_agenda_slide(content)
        elif template_num in [3, 4, 6, 7, 8, 11, 13, 16]:  # Table/grid slides
            self._create_table_slide(content)
        elif template_num in [9, 10]:  # Chart/process slides
            self._create_process_slide(content)
        elif template_num in [15, 16]:  # Contact/closing slides
            self._create_contact_slide(content)
        else:
            # Default: bullets slide
            self._create_bullets_slide(content)
    
    def _create_cover_slide(self, content: Dict):
        """Create cover/title slide"""
        slide = self.prs.slides.add_slide(self.prs.slide_layouts[0])  # Title slide layout
        
        title = slide.shapes.title
        if title and content['title']:
            title.text = content['title']
            title.text_frame.paragraphs[0].font.size = Pt(44)
            title.text_frame.paragraphs[0].font.color.rgb = self.COLORS['blue']
            title.text_frame.paragraphs[0].font.bold = True
        
        # Add subtitle
        if len(slide.placeholders) > 1 and (content['subtitle'] or content['paragraphs']):
            subtitle = slide.placeholders[1]
            subtitle.text = content['subtitle'] or (content['paragraphs'][0] if content['paragraphs'] else '')
            subtitle.text_frame.paragraphs[0].font.size = Pt(24)
            subtitle.text_frame.paragraphs[0].font.color.rgb = self.COLORS['gray']
    
    def _create_bullets_slide(self, content: Dict):
        """Create bullet points slide"""
        slide = self.prs.slides.add_slide(self.prs.slide_layouts[1])  # Title and content
        
        title = slide.shapes.title
        if title and content['title']:
            title.text = content['title']
            title.text_frame.paragraphs[0].font.color.rgb = self.COLORS['blue']
        
        # Add bullets
        if len(slide.placeholders) > 1:
            body = slide.placeholders[1]
            text_frame = body.text_frame
            text_frame.clear()
            
            bullets = content['bullets'] or content['paragraphs'][:5]
            for bullet_text in bullets:
                p = text_frame.add_paragraph()
                p.text = bullet_text
                p.level = 0
                p.font.size = Pt(18)
    
    def _create_agenda_slide(self, content: Dict):
        """Create agenda/table of contents slide"""
        self._create_bullets_slide(content)  # Similar to bullets
    
    def _create_table_slide(self, content: Dict):
        """Create slide with table"""
        slide = self.prs.slides.add_slide(self.prs.slide_layouts[5])  # Blank layout
        
        # Add title
        left = Inches(0.5)
        top = Inches(0.5)
        width = Inches(12.333)
        height = Inches(1)
        
        title_box = slide.shapes.add_textbox(left, top, width, height)
        title_frame = title_box.text_frame
        title_frame.text = content['title']
        title_frame.paragraphs[0].font.size = Pt(32)
        title_frame.paragraphs[0].font.color.rgb = self.COLORS['blue']
        title_frame.paragraphs[0].font.bold = True
        
        # Add table if exists
        if content['tables']:
            table_data = content['tables'][0]
            rows = len(table_data)
            cols = len(table_data[0]) if rows > 0 else 2
            
            left = Inches(1)
            top = Inches(2)
            width = Inches(11.333)
            height = Inches(4.5)
            
            table = slide.shapes.add_table(rows, cols, left, top, width, height).table
            
            # Fill table
            for row_idx, row_data in enumerate(table_data):
                for col_idx, cell_value in enumerate(row_data):
                    cell = table.rows[row_idx].cells[col_idx]
                    cell.text = str(cell_value)
                    cell.text_frame.paragraphs[0].font.size = Pt(14)
                    
                    # Header row styling
                    if row_idx == 0:
                        cell.fill.solid()
                        cell.fill.fore_color.rgb = self.COLORS['blue']
                        cell.text_frame.paragraphs[0].font.color.rgb = self.COLORS['white']
                        cell.text_frame.paragraphs[0].font.bold = True
        else:
            # No table - add bullets instead
            self._add_content_boxes(slide, content, start_top=2)
    
    def _create_process_slide(self, content: Dict):
        """Create process/methodology slide"""
        slide = self.prs.slides.add_slide(self.prs.slide_layouts[5])  # Blank
        
        # Add title
        left = Inches(0.5)
        top = Inches(0.5)
        width = Inches(12.333)
        height = Inches(1)
        
        title_box = slide.shapes.add_textbox(left, top, width, height)
        title_frame = title_box.text_frame
        title_frame.text = content['title']
        title_frame.paragraphs[0].font.size = Pt(32)
        title_frame.paragraphs[0].font.color.rgb = self.COLORS['blue']
        title_frame.paragraphs[0].font.bold = True
        
        # Add process steps as numbered boxes
        bullets = content['bullets'] or content['paragraphs']
        self._add_process_boxes(slide, bullets)
    
    def _create_contact_slide(self, content: Dict):
        """Create contact/closing slide"""
        slide = self.prs.slides.add_slide(self.prs.slide_layouts[5])  # Blank
        
        # Add title
        left = Inches(2)
        top = Inches(2)
        width = Inches(9.333)
        height = Inches(1.5)
        
        title_box = slide.shapes.add_textbox(left, top, width, height)
        title_frame = title_box.text_frame
        title_frame.text = content['title']
        title_frame.paragraphs[0].font.size = Pt(44)
        title_frame.paragraphs[0].font.color.rgb = self.COLORS['blue']
        title_frame.paragraphs[0].font.bold = True
        title_frame.paragraphs[0].alignment = PP_ALIGN.CENTER
        
        # Add contact info
        if content['paragraphs']:
            left = Inches(2)
            top = Inches(4)
            width = Inches(9.333)
            height = Inches(2)
            
            info_box = slide.shapes.add_textbox(left, top, width, height)
            info_frame = info_box.text_frame
            
            for paragraph in content['paragraphs'][:3]:
                p = info_frame.add_paragraph()
                p.text = paragraph
                p.font.size = Pt(18)
                p.alignment = PP_ALIGN.CENTER
    
    def _add_content_boxes(self, slide, content: Dict, start_top: float = 2):
        """Add content as text boxes"""
        bullets = content['bullets'] or content['paragraphs']
        
        for idx, bullet in enumerate(bullets[:6]):  # Max 6 items
            left = Inches(1)
            top = Inches(start_top + idx * 0.8)
            width = Inches(11.333)
            height = Inches(0.7)
            
            box = slide.shapes.add_textbox(left, top, width, height)
            frame = box.text_frame
            frame.text = f"• {bullet}"
            frame.paragraphs[0].font.size = Pt(16)
    
    def _add_process_boxes(self, slide, steps: List[str]):
        """Add process steps as numbered boxes"""
        num_steps = min(len(steps), 5)
        box_width = Inches(2.2)
        box_height = Inches(3)
        spacing = Inches(0.3)
        
        total_width = num_steps * box_width + (num_steps - 1) * spacing
        start_left = (Inches(13.333) - total_width) / 2
        top = Inches(2.5)
        
        for idx, step in enumerate(steps[:num_steps]):
            left = start_left + idx * (box_width + spacing)
            
            # Add shape (rectangle)
            shape = slide.shapes.add_shape(
                1,  # Rectangle
                left, top, box_width, box_height
            )
            shape.fill.solid()
            shape.fill.fore_color.rgb = self.COLORS['blue'] if idx % 2 == 0 else self.COLORS['green']
            shape.line.color.rgb = self.COLORS['blue']
            
            # Add number
            text_frame = shape.text_frame
            text_frame.clear()
            
            p = text_frame.add_paragraph()
            p.text = f"{idx + 1}"
            p.font.size = Pt(32)
            p.font.bold = True
            p.font.color.rgb = self.COLORS['white']
            p.alignment = PP_ALIGN.CENTER
            
            # Add step text
            p = text_frame.add_paragraph()
            p.text = step[:100]  # Truncate long text
            p.font.size = Pt(14)
            p.font.color.rgb = self.COLORS['white']
            p.alignment = PP_ALIGN.CENTER
    
    def save_presentation(self, output_path: str):
        """Save presentation to file"""
        if self.prs:
            self.prs.save(output_path)
            logger.info(f"Presentation saved to {output_path}")
        else:
            raise ValueError("No presentation created yet")
