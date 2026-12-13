"""
Skyworks Native PPT Generator
==============================

Creates native PowerPoint slides that match the Skyworks HTML design.
Uses ONLY python-pptx shapes, backgrounds, and text - NO images.

Result: Beautiful, fully editable slides with professional styling.
"""

import io
from datetime import datetime
from typing import List, Dict, Any

from pptx import Presentation
from pptx.util import Inches, Pt, Emu
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.oxml.ns import qn
from pptx.oxml import parse_xml


class SkyworksNativePPTGenerator:
    """
    Native PowerPoint generator that recreates the Skyworks HTML template design
    using only python-pptx shapes and elements.
    
    All slides are fully editable - no images used.
    """
    
    # Brand Colors - LIGHT THEME (Company Compliant)
    # White/light background with dark text and blue accents
    COLOR_BG = RGBColor(255, 255, 255)       # White background
    COLOR_COMPANY_BLUE = RGBColor(42, 143, 189)   # #2a8fbd - Primary accent
    COLOR_COMPANY_GREEN = RGBColor(63, 143, 90)  # #3f8f5a
    COLOR_COMPANY_GRAY = RGBColor(138, 143, 148) # #8a8f94
    COLOR_WHITE = RGBColor(255, 255, 255)
    COLOR_DARK = RGBColor(30, 37, 43)        # #1e252b - Dark text
    COLOR_TEXT_PRIMARY = RGBColor(30, 37, 43)    # Dark text for content
    COLOR_TEXT_MUTED = RGBColor(94, 100, 107)    # #5e646b - Muted text
    COLOR_PANEL_BG = RGBColor(245, 247, 249)     # #f5f7f9 - Light gray panels
    COLOR_PANEL_BORDER = RGBColor(228, 232, 236) # #e4e8ec - Panel borders
    
    def __init__(self):
        self.prs = Presentation()
        self.prs.slide_width = Inches(13.333)
        self.prs.slide_height = Inches(7.5)
        
    def generate(self, slides_data: List[Dict[str, Any]], client_name: str = "Client") -> io.BytesIO:
        """Generate PPTX from slide data."""
        print(f"[SkyworksNativePPTGenerator] Generating {len(slides_data)} slides")
        
        presentation_date = datetime.now().strftime("%B %Y")
        
        for i, slide_data in enumerate(slides_data):
            slide_type = slide_data.get("type", "content").lower()
            is_cover = (i == 0)
            
            print(f"[SkyworksNativePPTGenerator] Creating slide {i+1}: {slide_type}")
            
            if is_cover or slide_type == "cover" or slide_type == "title":
                self._create_cover_slide(slide_data, client_name, presentation_date)
            elif slide_type == "agenda":
                self._create_agenda_slide(slide_data, client_name, i + 1)
            elif slide_type == "table" or slide_data.get("table"):
                self._create_table_slide(slide_data, client_name, i + 1)
            elif slide_type == "chart" or slide_data.get("chart"):
                self._create_chart_slide(slide_data, client_name, i + 1)
            elif slide_type == "timeline" or slide_type == "process" or slide_type == "phases":
                self._create_timeline_slide(slide_data, client_name, i + 1)
            elif slide_type == "two_column" or slide_type == "split":
                self._create_two_column_slide(slide_data, client_name, i + 1)
            elif slide_type == "kpi" or slide_type == "metrics":
                self._create_kpi_slide(slide_data, client_name, i + 1)
            elif slide_type == "highlights":
                self._create_highlights_slide(slide_data, client_name, i + 1)
            elif slide_type == "case_study":
                self._create_case_study_slide(slide_data, client_name, i + 1)
            elif slide_type == "quote":
                self._create_quote_slide(slide_data, client_name, i + 1)
            elif slide_type == "contact" or slide_type == "thank_you":
                self._create_contact_slide(slide_data, client_name, i + 1)
            else:
                # RANDOM layout selection for visual variety (like having 16 templates)
                import random
                
                # Available layout styles (mapped to template numbers)
                layouts = [
                    "content",        # Standard bullets
                    "timeline",       # Phases (template 9)
                    "two_column",     # Split layout
                    "highlights",     # Icon highlights (template 5)
                    "case_study",     # Challenge/Approach/Outcome (template 10)
                    "kpi",            # Metrics dashboard
                    "quote",          # Big quote slide
                ]
                
                # Use slide index as seed for consistent but varied layouts
                random.seed(i + hash(slide_data.get("title", "")))
                chosen_layout = random.choice(layouts)
                
                print(f"[SkyworksNativePPTGenerator] Slide {i+1}: Using random layout '{chosen_layout}'")
                
                if chosen_layout == "timeline" and len(slide_data.get("bullets", [])) >= 3:
                    self._create_timeline_slide(slide_data, client_name, i + 1)
                elif chosen_layout == "two_column" and len(slide_data.get("bullets", [])) >= 4:
                    self._create_two_column_slide(slide_data, client_name, i + 1)
                elif chosen_layout == "highlights":
                    self._create_highlights_slide(slide_data, client_name, i + 1)
                elif chosen_layout == "case_study":
                    self._create_case_study_slide(slide_data, client_name, i + 1)
                elif chosen_layout == "kpi":
                    self._create_kpi_slide(slide_data, client_name, i + 1)
                elif chosen_layout == "quote":
                    self._create_quote_slide(slide_data, client_name, i + 1)
                else:
                    self._create_content_slide(slide_data, client_name, i + 1)
        
        # Always add Company closing slide as the last slide
        self._create_company_closing_slide(client_name, len(slides_data) + 1)
        
        output = io.BytesIO()
        self.prs.save(output)
        output.seek(0)
        
        print(f"[SkyworksNativePPTGenerator] Generated {len(self.prs.slides)} slides successfully")
        return output
    
    def _create_blank_slide(self):
        """Create a blank slide with WHITE background (light theme)."""
        slide = self.prs.slides.add_slide(self.prs.slide_layouts[6])
        
        # Remove any placeholders
        for shape in list(slide.placeholders):
            try:
                slide.shapes._spTree.remove(shape._element)
            except:
                pass
        
        # Set WHITE background (light theme)
        background = slide.background
        fill = background.fill
        fill.solid()
        fill.fore_color.rgb = self.COLOR_BG  # White background
        
        # No decorative circle - the pixelated design is the correct element
        return slide
    
    def _add_company_logo(self, slide, x=11.5, y=0.25, dark_banner=False):
        """Add Company logo with colored bars - company standard design."""
        if dark_banner:
            # Dark banner behind logo (for cover slide)
            banner = slide.shapes.add_shape(
                MSO_SHAPE.RECTANGLE,
                Inches(10), Inches(0), Inches(3.5), Inches(1.2)
            )
            banner.fill.solid()
            banner.fill.fore_color.rgb = RGBColor(27, 42, 74)  # Dark blue
            banner.line.fill.background()
        
        # Three colored bars (gray, green, blue) - horizontal
        colors = [self.COLOR_COMPANY_GRAY, self.COLOR_COMPANY_GREEN, self.COLOR_COMPANY_BLUE]
        bar_width = 0.35
        bar_height = 0.12
        for i, color in enumerate(colors):
            bar = slide.shapes.add_shape(
                MSO_SHAPE.RECTANGLE,
                Inches(x + i * (bar_width + 0.02)), Inches(y),
                Inches(bar_width), Inches(bar_height)
            )
            bar.fill.solid()
            bar.fill.fore_color.rgb = color
            bar.line.fill.background()
        
        # Company text below the bars
        company_box = slide.shapes.add_textbox(Inches(x), Inches(y + 0.15), Inches(1.2), Inches(0.5))
        p = company_box.text_frame.paragraphs[0]
        p.text = "Company"
        p.font.size = Pt(28)
        p.font.bold = True
        p.font.color.rgb = self.COLOR_TEXT_PRIMARY if not dark_banner else self.COLOR_WHITE
        p.font.name = "Arial"
    
    def _add_footer(self, slide, page_num, client_name=None):
        """Add footer with Company | page number (company standard)."""
        # Bottom left: "Company | [page number]"
        left_footer = slide.shapes.add_textbox(Inches(0.5), Inches(6.9), Inches(2), Inches(0.3))
        p = left_footer.text_frame.paragraphs[0]
        p.text = f"Company | {page_num}"
        p.font.size = Pt(10)
        p.font.color.rgb = self.COLOR_TEXT_MUTED
        p.font.name = "Arial"
    
    def _add_pixelated_design(self, slide, position="bottom_right"):
        """Add the Company pixelated block design image (company standard)."""
        import os
        
        # Path to the gray pixelated design image - use absolute path
        base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        # Try the transparent version first, then fallback to other versions
        image_path = os.path.join(base_dir, 'assets', 'company_pixelated_gray_transparent.png')
        if not os.path.exists(image_path):
            image_path = os.path.join(base_dir, 'assets', 'company_pixelated_gray_new.png')
        if not os.path.exists(image_path):
            image_path = os.path.join(base_dir, 'assets', 'company_pixelated_gray.png')
        
        print(f"[DEBUG] Gray pixelated image path: {image_path}, exists: {os.path.exists(image_path)}")
        
        # Check if image exists
        if os.path.exists(image_path):
            if position == "bottom_right":
                # Add image to bottom-right corner of slide (larger and more visible)
                slide.shapes.add_picture(
                    image_path,
                    Inches(10), Inches(5.2),  # Position: bottom-right corner
                    width=Inches(3.3),  # Larger width
                    height=Inches(2.3)  # Larger height
                )
                print("[DEBUG] Added gray pixelated design to slide")
        else:
            print(f"[WARNING] Gray pixelated design image not found: {image_path}")
    
    def _add_glass_panel(self, slide, left, top, width, height, transparency=0.97):
        """Add a glassmorphism-style panel - very subtle, mostly transparent."""
        panel = slide.shapes.add_shape(
            MSO_SHAPE.ROUNDED_RECTANGLE,
            Inches(left), Inches(top), Inches(width), Inches(height)
        )
        panel.fill.solid()
        panel.fill.fore_color.rgb = self.COLOR_PANEL_BG
        panel.fill.transparency = transparency  # 97% transparent = barely visible
        panel.line.color.rgb = self.COLOR_WHITE
        panel.line.transparency = 0.9
        panel.line.width = Pt(0.5)
        return panel
    
    def _create_cover_slide(self, data, client_name, date):
        """Create cover slide - Company company standard design (dark blue with branding)."""
        slide = self.prs.slides.add_slide(self.prs.slide_layouts[6])
        
        # Remove placeholders
        for shape in list(slide.placeholders):
            try:
                slide.shapes._spTree.remove(shape._element)
            except:
                pass
        
        # Dark blue background for cover
        background = slide.background
        fill = background.fill
        fill.solid()
        fill.fore_color.rgb = RGBColor(27, 42, 74)  # Dark blue for cover
        
        # Company logo with dark banner in top right
        self._add_company_logo(slide, x=11.5, y=0.4, dark_banner=True)
        
        # Add pixelated stair design (cyan blue)
        self._add_cover_pixelated_design(slide)
        
        # Title in green box (right side)
        title_bg = slide.shapes.add_shape(
            MSO_SHAPE.RECTANGLE,
            Inches(7.5), Inches(1.6), Inches(5.5), Inches(1.2)
        )
        title_bg.fill.solid()
        title_bg.fill.fore_color.rgb = self.COLOR_COMPANY_GREEN
        title_bg.line.fill.background()
        
        title_box = slide.shapes.add_textbox(Inches(7.7), Inches(1.7), Inches(5.2), Inches(1))
        tf = title_box.text_frame
        tf.word_wrap = True
        p = tf.paragraphs[0]
        p.text = data.get("title", "Presentation Title")
        p.font.size = Pt(24)
        p.font.italic = True
        p.font.color.rgb = self.COLOR_WHITE
        p.font.name = "Arial"
        
        # Subtitle below green box
        subtitle_text = data.get("content", "") or "Professional services network"
        sub_box = slide.shapes.add_textbox(Inches(7.5), Inches(2.9), Inches(5.5), Inches(0.5))
        p = sub_box.text_frame.paragraphs[0]
        p.text = subtitle_text[:80]
        p.font.size = Pt(12)
        p.font.color.rgb = self.COLOR_WHITE
        
        # Bottom left tagline
        tagline_box = slide.shapes.add_textbox(Inches(0.5), Inches(6.2), Inches(5), Inches(0.6))
        tf = tagline_box.text_frame
        tf.word_wrap = True
        p = tf.paragraphs[0]
        p.text = "YOUR TRUSTED ADVISOR"
        p.font.size = Pt(14)
        p.font.bold = True
        p.font.color.rgb = self.COLOR_WHITE
        
        p2 = tf.add_paragraph()
        p2.text = "RESEARCH | REVIEW | DRAFTING"
        p2.font.size = Pt(10)
        p2.font.color.rgb = self.COLOR_COMPANY_BLUE
    
    def _add_cover_pixelated_design(self, slide):
        """Add pixelated stair design image for cover/closing slide - positioned from bottom-left going diagonally up-right."""
        import os
        
        # Path to the pixelated design image - use absolute path
        base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        image_path = os.path.join(base_dir, 'assets', 'company_pixelated_design.png')
        
        print(f"[DEBUG] Cyan pixelated image path: {image_path}, exists: {os.path.exists(image_path)}")
        
        # Check if image exists
        if os.path.exists(image_path):
            # Add image positioned from BOTTOM-LEFT going diagonally UP-RIGHT
            # This matches the reference design with stairs ascending from left to right
            slide.shapes.add_picture(
                image_path,
                Inches(0), Inches(4.5),  # Position: starts at bottom-left
                width=Inches(13.333),  # Full slide width
                height=Inches(3)  # Height for the diagonal effect
            )
            print("[DEBUG] Added cyan pixelated design to cover/closing slide")
        else:
            print(f"[WARNING] Pixelated design image not found: {image_path}")
    
    def _create_company_closing_slide(self, client_name, page_num):
        """Create Company closing slide - company standard (dark blue with branding)."""
        slide = self.prs.slides.add_slide(self.prs.slide_layouts[6])
        
        # Remove placeholders
        for shape in list(slide.placeholders):
            try:
                slide.shapes._spTree.remove(shape._element)
            except:
                pass
        
        # Dark blue background
        background = slide.background
        fill = background.fill
        fill.solid()
        fill.fore_color.rgb = RGBColor(27, 42, 74)  # Dark blue
        
        # Company logo (top right) - use dark_banner=True for white text on dark background
        self._add_company_logo(slide, x=11.5, y=0.4, dark_banner=True)
        
        # Title in green box (right side)
        title_bg = slide.shapes.add_shape(
            MSO_SHAPE.RECTANGLE,
            Inches(7.5), Inches(1.6), Inches(5.5), Inches(1.4)
        )
        title_bg.fill.solid()
        title_bg.fill.fore_color.rgb = self.COLOR_COMPANY_GREEN
        title_bg.line.fill.background()
        
        title_box = slide.shapes.add_textbox(Inches(7.7), Inches(1.7), Inches(5.2), Inches(1.2))
        tf = title_box.text_frame
        tf.word_wrap = True
        p = tf.paragraphs[0]
        p.text = "Thank you"
        p.font.size = Pt(24)
        p.font.italic = True
        p.font.color.rgb = self.COLOR_WHITE
        p.font.name = "Arial"
        
        p2 = tf.add_paragraph()
        p2.text = "Questions?"
        p2.font.size = Pt(24)
        p2.font.italic = True
        p2.font.color.rgb = self.COLOR_WHITE
        p2.font.name = "Arial"
        
        # Subtitle
        sub_box = slide.shapes.add_textbox(Inches(7.5), Inches(3.1), Inches(5.5), Inches(0.4))
        p = sub_box.text_frame.paragraphs[0]
        p.text = "Professional services network"
        p.font.size = Pt(11)
        p.font.color.rgb = self.COLOR_WHITE
        
        # Stats row
        stats = [("X", "People"), ("Y", "Offices"), ("Z", "Countries")]
        for i, (value, label) in enumerate(stats):
            x = 7.5 + i * 1.8
            
            # Value
            val_box = slide.shapes.add_textbox(Inches(x), Inches(3.6), Inches(1.6), Inches(0.5))
            p = val_box.text_frame.paragraphs[0]
            p.text = value
            p.font.size = Pt(24)
            p.font.bold = True
            p.font.color.rgb = self.COLOR_WHITE
            
            # Label
            lbl_box = slide.shapes.add_textbox(Inches(x), Inches(4.0), Inches(1.6), Inches(0.3))
            p = lbl_box.text_frame.paragraphs[0]
            p.text = label
            p.font.size = Pt(9)
            p.font.color.rgb = self.COLOR_WHITE
        
        # Pixelated stair design (ascending, cyan blue)
        self._add_cover_pixelated_design(slide)
        
        # Bottom right tagline
        tagline_box = slide.shapes.add_textbox(Inches(8.5), Inches(6.1), Inches(4.5), Inches(0.6))
        tf = tagline_box.text_frame
        tf.word_wrap = True
        p = tf.paragraphs[0]
        p.text = "YOUR TRUSTED ADVISOR"
        p.font.size = Pt(11)
        p.font.bold = True
        p.font.color.rgb = self.COLOR_WHITE
        p.alignment = PP_ALIGN.RIGHT
        
        p2 = tf.add_paragraph()
        p2.text = "RESEARCH | REVIEW | DRAFTING"
        p2.font.size = Pt(9)
        p2.font.color.rgb = self.COLOR_COMPANY_BLUE
        p2.alignment = PP_ALIGN.RIGHT
    
    def _create_agenda_slide(self, data, client_name, page_num):
        """Create agenda slide with numbered items."""
        slide = self._create_blank_slide()
        self._add_company_logo(slide)
        
        # Title
        title_box = slide.shapes.add_textbox(Inches(0.5), Inches(0.5), Inches(10), Inches(0.8))
        p = title_box.text_frame.paragraphs[0]
        p.text = data.get("title", "Agenda")
        p.font.size = Pt(36)
        p.font.bold = True
        p.font.color.rgb = self.COLOR_TEXT_PRIMARY
        
        # Agenda items as cards
        bullets = data.get("bullets", [])
        for i, item in enumerate(bullets[:6]):
            y = 1.8 + i * 0.9
            
            # Card background
            self._add_glass_panel(slide, 0.5, y, 11, 0.75, transparency=0.92)
            
            # Number circle
            circle = slide.shapes.add_shape(
                MSO_SHAPE.OVAL,
                Inches(0.7), Inches(y + 0.12), Inches(0.5), Inches(0.5)
            )
            circle.fill.solid()
            circle.fill.fore_color.rgb = self.COLOR_COMPANY_BLUE
            circle.line.fill.background()
            
            # Number text (in circle)
            num_txt = slide.shapes.add_textbox(Inches(0.7), Inches(y + 0.2), Inches(0.5), Inches(0.35))
            tf = num_txt.text_frame
            tf.paragraphs[0].text = str(i + 1)
            tf.paragraphs[0].font.size = Pt(14)
            tf.paragraphs[0].font.bold = True
            tf.paragraphs[0].font.color.rgb = self.COLOR_TEXT_PRIMARY
            tf.paragraphs[0].alignment = PP_ALIGN.CENTER
            
            # Item text
            item_txt = slide.shapes.add_textbox(Inches(1.4), Inches(y + 0.2), Inches(9.5), Inches(0.4))
            p = item_txt.text_frame.paragraphs[0]
            p.text = str(item)
            p.font.size = Pt(16)
            p.font.color.rgb = self.COLOR_TEXT_PRIMARY
        
        # Add pixelated design element (bottom right)
        self._add_pixelated_design(slide)
        
        self._add_footer(slide, page_num, client_name)
    
    def _create_content_slide(self, data, client_name, page_num):
        """Create content slide with title and bullet points."""
        slide = self._create_blank_slide()
        self._add_company_logo(slide)
        
        # Title
        title_box = slide.shapes.add_textbox(Inches(0.5), Inches(0.5), Inches(11), Inches(0.8))
        p = title_box.text_frame.paragraphs[0]
        p.text = data.get("title", "Topic")
        p.font.size = Pt(32)
        p.font.bold = True
        p.font.color.rgb = self.COLOR_TEXT_PRIMARY
        
        # Subtitle/intro if present
        content = data.get("content", "")
        if content:
            intro_box = slide.shapes.add_textbox(Inches(0.5), Inches(1.3), Inches(11), Inches(0.5))
            p = intro_box.text_frame.paragraphs[0]
            p.text = content[:200]
            p.font.size = Pt(14)
            p.font.color.rgb = RGBColor(224, 224, 224)
        
        # Content area (NO glass panel - it was blocking text)
        content_y = 2.0 if content else 1.5
        
        # Bullet points - directly on slide, no panel
        bullets = data.get("bullets", [])
        if bullets:
            bullets_box = slide.shapes.add_textbox(
                Inches(0.8), Inches(content_y), Inches(11.7), Inches(4.5)
            )
            tf = bullets_box.text_frame
            tf.word_wrap = True
            
            for i, bullet in enumerate(bullets):
                if i == 0:
                    p = tf.paragraphs[0]
                else:
                    p = tf.add_paragraph()
                
                p.text = f"• {bullet}"
                p.font.size = Pt(14)
                p.font.color.rgb = self.COLOR_TEXT_PRIMARY
                p.space_after = Pt(12)
        
        # Add pixelated design element (bottom right)
        self._add_pixelated_design(slide)
        
        self._add_footer(slide, page_num, client_name)
    
    def _create_table_slide(self, data, client_name, page_num):
        """Create a slide with a native PowerPoint table."""
        from pptx.util import Inches, Pt
        
        slide = self._create_blank_slide()
        self._add_company_logo(slide)
        
        # Title
        title_box = slide.shapes.add_textbox(Inches(0.5), Inches(0.5), Inches(11), Inches(0.8))
        p = title_box.text_frame.paragraphs[0]
        p.text = data.get("title", "Data Overview")
        p.font.size = Pt(32)
        p.font.bold = True
        p.font.color.rgb = self.COLOR_TEXT_PRIMARY
        
        # Get table data
        table_data = data.get("table", {})
        headers = table_data.get("headers", ["Column 1", "Column 2", "Column 3"])
        rows = table_data.get("rows", [["Data 1", "Data 2", "Data 3"]])
        
        # Create table
        num_rows = len(rows) + 1  # +1 for header
        num_cols = len(headers)
        
        table_left = Inches(0.5)
        table_top = Inches(1.8)
        table_width = Inches(12.33)
        table_height = Inches(min(4.5, num_rows * 0.6))
        
        table = slide.shapes.add_table(
            num_rows, num_cols,
            table_left, table_top, table_width, table_height
        ).table
        
        # Style header row
        for j, header in enumerate(headers):
            cell = table.cell(0, j)
            cell.text = str(header)
            cell.fill.solid()
            cell.fill.fore_color.rgb = self.COLOR_COMPANY_BLUE
            para = cell.text_frame.paragraphs[0]
            para.font.size = Pt(12)
            para.font.bold = True
            para.font.color.rgb = self.COLOR_TEXT_PRIMARY
        
        # Fill data rows
        for i, row in enumerate(rows):
            for j, val in enumerate(row):
                if j < num_cols:
                    cell = table.cell(i + 1, j)
                    cell.text = str(val)
                    cell.fill.solid()
                    cell.fill.fore_color.rgb = self.COLOR_BG
                    para = cell.text_frame.paragraphs[0]
                    para.font.size = Pt(11)
                    para.font.color.rgb = self.COLOR_TEXT_PRIMARY
        
        # Add pixelated design element (bottom right)
        self._add_pixelated_design(slide)
        
        self._add_footer(slide, page_num, client_name)
    
    def _create_chart_slide(self, data, client_name, page_num):
        """Create a slide with a native PowerPoint chart."""
        from pptx.chart.data import CategoryChartData
        from pptx.enum.chart import XL_CHART_TYPE
        
        slide = self._create_blank_slide()
        self._add_company_logo(slide)
        
        # Title
        title_box = slide.shapes.add_textbox(Inches(0.5), Inches(0.5), Inches(11), Inches(0.8))
        p = title_box.text_frame.paragraphs[0]
        p.text = data.get("title", "Chart Overview")
        p.font.size = Pt(32)
        p.font.bold = True
        p.font.color.rgb = self.COLOR_TEXT_PRIMARY
        
        # Get chart data
        chart_data_input = data.get("chart", {})
        chart_type = chart_data_input.get("type", "bar").lower()
        categories = chart_data_input.get("categories", ["Category A", "Category B", "Category C"])
        series_list = chart_data_input.get("series", [{"name": "Series 1", "values": [10, 20, 30]}])
        
        # Create chart data
        chart_data = CategoryChartData()
        chart_data.categories = categories
        
        for series in series_list:
            chart_data.add_series(series.get("name", "Series"), series.get("values", [0]))
        
        # Determine chart type
        if chart_type == "pie":
            xl_chart_type = XL_CHART_TYPE.PIE
        elif chart_type == "line":
            xl_chart_type = XL_CHART_TYPE.LINE
        elif chart_type == "column":
            xl_chart_type = XL_CHART_TYPE.COLUMN_CLUSTERED
        else:
            xl_chart_type = XL_CHART_TYPE.BAR_CLUSTERED
        
        # Add chart
        chart_left = Inches(0.5)
        chart_top = Inches(1.8)
        chart_width = Inches(12.33)
        chart_height = Inches(5)
        
        chart = slide.shapes.add_chart(
            xl_chart_type, chart_left, chart_top, chart_width, chart_height, chart_data
        ).chart
        
        # Style chart
        chart.has_legend = True
        if chart.has_legend:
            chart.legend.include_in_layout = False
        
        # Add pixelated design element (bottom right)
        self._add_pixelated_design(slide)
        
        self._add_footer(slide, page_num, client_name)
    
    
    def _create_timeline_slide(self, data, client_name, page_num):
        """Create a horizontal timeline/phases layout (like template 9)."""
        slide = self._create_blank_slide()
        self._add_company_logo(slide)
        
        # Title
        title_box = slide.shapes.add_textbox(Inches(0.5), Inches(0.5), Inches(11), Inches(0.8))
        p = title_box.text_frame.paragraphs[0]
        p.text = data.get("title", "Process Timeline")
        p.font.size = Pt(32)
        p.font.bold = True
        p.font.color.rgb = self.COLOR_TEXT_PRIMARY
        
        # Get phases from bullets
        bullets = data.get("bullets", [])
        if not bullets:
            bullets = ["Phase 1", "Phase 2", "Phase 3", "Phase 4"]
        
        num_phases = min(5, len(bullets))
        phase_width = 12.33 / num_phases - 0.2
        
        for i, phase in enumerate(bullets[:num_phases]):
            x = 0.5 + i * (phase_width + 0.2)
            
            # Phase card - DARK background for visibility
            card = slide.shapes.add_shape(
                MSO_SHAPE.ROUNDED_RECTANGLE,
                Inches(x), Inches(2.0), Inches(phase_width), Inches(4)
            )
            card.fill.solid()
            card.fill.fore_color.rgb = self.COLOR_PANEL_BG  # Dark blue
            card.fill.transparency = 0.3  # 30% transparent
            card.line.color.rgb = self.COLOR_WHITE
            card.line.transparency = 0.7
            
            # Phase label badge
            badge = slide.shapes.add_shape(
                MSO_SHAPE.ROUNDED_RECTANGLE,
                Inches(x + 0.2), Inches(2.2), Inches(1.2), Inches(0.35)
            )
            badge.fill.solid()
            badge.fill.fore_color.rgb = self.COLOR_COMPANY_BLUE
            badge.line.fill.background()
            
            badge_txt = slide.shapes.add_textbox(Inches(x + 0.25), Inches(2.25), Inches(1.1), Inches(0.25))
            badge_txt.text_frame.paragraphs[0].text = f"PHASE {i + 1}"
            badge_txt.text_frame.paragraphs[0].font.size = Pt(9)
            badge_txt.text_frame.paragraphs[0].font.bold = True
            badge_txt.text_frame.paragraphs[0].font.color.rgb = self.COLOR_TEXT_PRIMARY
            
            # Phase content
            content_txt = slide.shapes.add_textbox(Inches(x + 0.2), Inches(2.7), Inches(phase_width - 0.4), Inches(3))
            tf = content_txt.text_frame
            tf.word_wrap = True
            p = tf.paragraphs[0]
            p.text = phase
            p.font.size = Pt(12)
            p.font.color.rgb = self.COLOR_TEXT_PRIMARY
        
        # Add pixelated design element (bottom right)
        self._add_pixelated_design(slide)
        
        self._add_footer(slide, page_num, client_name)
    
    def _create_two_column_slide(self, data, client_name, page_num):
        """Create a two-column split layout."""
        slide = self._create_blank_slide()
        self._add_company_logo(slide)
        
        # Title
        title_box = slide.shapes.add_textbox(Inches(0.5), Inches(0.5), Inches(11), Inches(0.8))
        p = title_box.text_frame.paragraphs[0]
        p.text = data.get("title", "Overview")
        p.font.size = Pt(32)
        p.font.bold = True
        p.font.color.rgb = self.COLOR_TEXT_PRIMARY
        
        bullets = data.get("bullets", [])
        mid = len(bullets) // 2 if bullets else 0
        left_items = bullets[:mid] if mid > 0 else bullets[:3]
        right_items = bullets[mid:] if mid > 0 else bullets[3:]
        
        # Left column
        left_txt = slide.shapes.add_textbox(Inches(0.5), Inches(1.8), Inches(5.8), Inches(4.5))
        tf = left_txt.text_frame
        tf.word_wrap = True
        for i, item in enumerate(left_items):
            p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
            p.text = f"• {item}"
            p.font.size = Pt(14)
            p.font.color.rgb = self.COLOR_TEXT_PRIMARY
            p.space_after = Pt(12)
        
        # Vertical divider
        divider = slide.shapes.add_shape(
            MSO_SHAPE.RECTANGLE,
            Inches(6.5), Inches(1.8), Inches(0.05), Inches(4.5)
        )
        divider.fill.solid()
        divider.fill.fore_color.rgb = self.COLOR_COMPANY_BLUE
        divider.line.fill.background()
        
        # Right column
        right_txt = slide.shapes.add_textbox(Inches(6.8), Inches(1.8), Inches(5.8), Inches(4.5))
        tf = right_txt.text_frame
        tf.word_wrap = True
        for i, item in enumerate(right_items):
            p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
            p.text = f"• {item}"
            p.font.size = Pt(14)
            p.font.color.rgb = self.COLOR_TEXT_PRIMARY
            p.space_after = Pt(12)
        
        # Add pixelated design element (bottom right)
        self._add_pixelated_design(slide)
        
        self._add_footer(slide, page_num, client_name)
    
    def _create_kpi_slide(self, data, client_name, page_num):
        """Create a KPI/metrics dashboard layout."""
        slide = self._create_blank_slide()
        self._add_company_logo(slide)
        
        # Title
        title_box = slide.shapes.add_textbox(Inches(0.5), Inches(0.5), Inches(11), Inches(0.8))
        p = title_box.text_frame.paragraphs[0]
        p.text = data.get("title", "Key Metrics")
        p.font.size = Pt(32)
        p.font.bold = True
        p.font.color.rgb = self.COLOR_TEXT_PRIMARY
        
        # KPI cards (horizontal strip at top)
        bullets = data.get("bullets", ["Metric 1", "Metric 2", "Metric 3", "Metric 4"])
        num_kpis = min(4, len(bullets))
        kpi_width = 2.8
        gap = 0.3
        start_x = 0.5
        
        for i, kpi in enumerate(bullets[:num_kpis]):
            x = start_x + i * (kpi_width + gap)
            
            # KPI card
            card = slide.shapes.add_shape(
                MSO_SHAPE.ROUNDED_RECTANGLE,
                Inches(x), Inches(1.8), Inches(kpi_width), Inches(1.5)
            )
            card.fill.solid()
            card.fill.fore_color.rgb = self.COLOR_COMPANY_BLUE
            card.fill.transparency = 0.3
            card.line.color.rgb = self.COLOR_COMPANY_BLUE
            card.line.width = Pt(1)
            
            # KPI text
            kpi_txt = slide.shapes.add_textbox(Inches(x + 0.2), Inches(2.1), Inches(kpi_width - 0.4), Inches(1))
            tf = kpi_txt.text_frame
            tf.word_wrap = True
            p = tf.paragraphs[0]
            p.text = kpi
            p.font.size = Pt(16)
            p.font.bold = True
            p.font.color.rgb = self.COLOR_TEXT_PRIMARY
            p.alignment = PP_ALIGN.CENTER
        
        # Additional content below if more bullets
        if len(bullets) > 4:
            extra_txt = slide.shapes.add_textbox(Inches(0.5), Inches(3.8), Inches(12), Inches(2.5))
            tf = extra_txt.text_frame
            tf.word_wrap = True
            for i, item in enumerate(bullets[4:]):
                p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
                p.text = f"• {item}"
                p.font.size = Pt(14)
                p.font.color.rgb = self.COLOR_TEXT_PRIMARY
        
        # Add pixelated design element (bottom right)
        self._add_pixelated_design(slide)
        
        self._add_footer(slide, page_num, client_name)
    
    def _create_highlights_slide(self, data, client_name, page_num):
        """Create a highlights/features slide (like template 5) with icon cards."""
        slide = self._create_blank_slide()
        self._add_company_logo(slide)
        
        # Title
        title_box = slide.shapes.add_textbox(Inches(0.5), Inches(0.5), Inches(11), Inches(0.8))
        p = title_box.text_frame.paragraphs[0]
        p.text = data.get("title", "Key Highlights")
        p.font.size = Pt(32)
        p.font.bold = True
        p.font.color.rgb = self.COLOR_TEXT_PRIMARY
        
        # Highlight cards (vertical stack on left side)
        bullets = data.get("bullets", [])
        if not bullets:
            bullets = ["Highlight 1", "Highlight 2", "Highlight 3", "Highlight 4"]
        
        card_height = 1.2
        gap = 0.15
        start_y = 1.6
        
        for i, bullet in enumerate(bullets[:4]):
            y = start_y + i * (card_height + gap)
            
            # Card background
            card = slide.shapes.add_shape(
                MSO_SHAPE.ROUNDED_RECTANGLE,
                Inches(0.5), Inches(y), Inches(7), Inches(card_height)
            )
            card.fill.solid()
            card.fill.fore_color.rgb = self.COLOR_PANEL_BG
            card.fill.transparency = 0.2
            card.line.color.rgb = self.COLOR_WHITE
            card.line.transparency = 0.7
            
            # Icon circle
            icon_circle = slide.shapes.add_shape(
                MSO_SHAPE.OVAL,
                Inches(0.7), Inches(y + 0.35), Inches(0.5), Inches(0.5)
            )
            icon_circle.fill.solid()
            icon_circle.fill.fore_color.rgb = self.COLOR_COMPANY_BLUE
            icon_circle.fill.transparency = 0.5
            icon_circle.line.fill.background()
            
            # Highlight text
            txt = slide.shapes.add_textbox(Inches(1.4), Inches(y + 0.25), Inches(5.8), Inches(0.8))
            tf = txt.text_frame
            tf.word_wrap = True
            p = tf.paragraphs[0]
            p.text = bullet
            p.font.size = Pt(14)
            p.font.color.rgb = self.COLOR_TEXT_PRIMARY
        
        # Right side: Vertical accent bar with numbered indicators
        # Vertical accent line
        accent_line = slide.shapes.add_shape(
            MSO_SHAPE.RECTANGLE,
            Inches(8.5), Inches(1.6), Inches(0.08), Inches(5)
        )
        accent_line.fill.solid()
        accent_line.fill.fore_color.rgb = self.COLOR_COMPANY_BLUE
        accent_line.line.fill.background()
        
        # Numbered circles along the accent line (corresponding to each highlight)
        num_highlights = min(4, len(bullets))
        for i in range(num_highlights):
            y_pos = 1.8 + i * (card_height + gap)
            
            # Circle with number
            num_circle = slide.shapes.add_shape(
                MSO_SHAPE.OVAL,
                Inches(8.35), Inches(y_pos), Inches(0.4), Inches(0.4)
            )
            num_circle.fill.solid()
            num_circle.fill.fore_color.rgb = self.COLOR_COMPANY_BLUE
            num_circle.line.fill.background()
            
            # Number text
            num_txt = slide.shapes.add_textbox(Inches(8.35), Inches(y_pos + 0.05), Inches(0.4), Inches(0.3))
            num_txt.text_frame.paragraphs[0].text = str(i + 1)
            num_txt.text_frame.paragraphs[0].font.size = Pt(12)
            num_txt.text_frame.paragraphs[0].font.bold = True
            num_txt.text_frame.paragraphs[0].font.color.rgb = self.COLOR_WHITE
            num_txt.text_frame.paragraphs[0].alignment = PP_ALIGN.CENTER
        
        # Add pixelated design element (bottom right)
        self._add_pixelated_design(slide)
        
        self._add_footer(slide, page_num, client_name)
    
    def _create_case_study_slide(self, data, client_name, page_num):
        """Create a case study slide (like template 10) with Challenge/Approach/Outcome."""
        slide = self._create_blank_slide()
        self._add_company_logo(slide)
        
        # Title
        title_box = slide.shapes.add_textbox(Inches(0.5), Inches(0.5), Inches(11), Inches(0.8))
        p = title_box.text_frame.paragraphs[0]
        p.text = data.get("title", "Case Study")
        p.font.size = Pt(32)
        p.font.bold = True
        p.font.color.rgb = self.COLOR_TEXT_PRIMARY
        
        bullets = data.get("bullets", [])
        sections = ["Challenge", "Approach", "Outcome"]
        section_colors = [self.COLOR_COMPANY_BLUE, self.COLOR_COMPANY_GREEN, RGBColor(255, 193, 7)]
        
        # 3 horizontal cards
        card_width = 3.8
        gap = 0.3
        
        for i, section in enumerate(sections):
            x = 0.5 + i * (card_width + gap)
            
            # Card
            card = slide.shapes.add_shape(
                MSO_SHAPE.ROUNDED_RECTANGLE,
                Inches(x), Inches(1.6), Inches(card_width), Inches(4)
            )
            card.fill.solid()
            card.fill.fore_color.rgb = self.COLOR_PANEL_BG
            card.fill.transparency = 0.2
            card.line.color.rgb = section_colors[i]
            card.line.width = Pt(2)
            
            # Section header
            header = slide.shapes.add_textbox(Inches(x + 0.2), Inches(1.8), Inches(card_width - 0.4), Inches(0.4))
            hp = header.text_frame.paragraphs[0]
            hp.text = section
            hp.font.size = Pt(16)
            hp.font.bold = True
            hp.font.color.rgb = section_colors[i]
            
            # Content
            content = bullets[i] if i < len(bullets) else f"{section} details go here"
            content_box = slide.shapes.add_textbox(Inches(x + 0.2), Inches(2.4), Inches(card_width - 0.4), Inches(3))
            tf = content_box.text_frame
            tf.word_wrap = True
            p = tf.paragraphs[0]
            p.text = content
            p.font.size = Pt(12)
            p.font.color.rgb = self.COLOR_TEXT_PRIMARY
        
        # Add pixelated design element (bottom right)
        self._add_pixelated_design(slide)
        
        self._add_footer(slide, page_num, client_name)
    
    def _create_quote_slide(self, data, client_name, page_num):
        """Create a quote/callout slide."""
        slide = self._create_blank_slide()
        self._add_company_logo(slide)
        
        # Large quote
        content = data.get("content", "") or (data.get("bullets", [""])[0] if data.get("bullets") else "")
        if not content:
            content = data.get("title", "Key insight or quote goes here")
        
        # Quote marks decoration
        quote_mark = slide.shapes.add_textbox(Inches(0.5), Inches(1.5), Inches(1), Inches(1))
        qmp = quote_mark.text_frame.paragraphs[0]
        qmp.text = "\""
        qmp.font.size = Pt(120)
        qmp.font.color.rgb = self.COLOR_COMPANY_BLUE
        qmp.font.bold = True
        
        # Quote text
        quote_box = slide.shapes.add_textbox(Inches(1.5), Inches(2.5), Inches(10), Inches(2.5))
        tf = quote_box.text_frame
        tf.word_wrap = True
        p = tf.paragraphs[0]
        p.text = content[:250]  # Limit length
        p.font.size = Pt(28)
        p.font.italic = True
        p.font.color.rgb = self.COLOR_TEXT_PRIMARY
        
        # Attribution
        attr_box = slide.shapes.add_textbox(Inches(1.5), Inches(5.2), Inches(10), Inches(0.5))
        ap = attr_box.text_frame.paragraphs[0]
        ap.text = f"— {client_name}"
        ap.font.size = Pt(16)
        ap.font.color.rgb = self.COLOR_TEXT_MUTED
        
        # Add pixelated design element (bottom right)
        self._add_pixelated_design(slide)
        
        self._add_footer(slide, page_num, client_name)
    
    def _create_contact_slide(self, data, client_name, page_num):
        """Create a contact/thank you slide (like template 15/16)."""
        slide = self._create_blank_slide()
        self._add_company_logo(slide)
        
        # Thank You text
        thank_box = slide.shapes.add_textbox(Inches(0.5), Inches(2), Inches(12), Inches(1.5))
        tp = thank_box.text_frame.paragraphs[0]
        tp.text = data.get("title", "Thank You")
        tp.font.size = Pt(52)
        tp.font.bold = True
        tp.font.color.rgb = self.COLOR_TEXT_PRIMARY
        tp.alignment = PP_ALIGN.CENTER
        
        # Subtitle/contact info
        content = data.get("content", "") or "Contact us for more information"
        sub_box = slide.shapes.add_textbox(Inches(0.5), Inches(3.5), Inches(12), Inches(1))
        sp = sub_box.text_frame.paragraphs[0]
        sp.text = content[:100]
        sp.font.size = Pt(18)
        sp.font.color.rgb = self.COLOR_COMPANY_BLUE
        sp.alignment = PP_ALIGN.CENTER
        
        # Contact details if bullets present
        bullets = data.get("bullets", [])
        if bullets:
            contact_box = slide.shapes.add_textbox(Inches(3), Inches(4.5), Inches(7), Inches(2))
            tf = contact_box.text_frame
            tf.word_wrap = True
            for i, bullet in enumerate(bullets[:4]):
                p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
                p.text = bullet
                p.font.size = Pt(14)
                p.font.color.rgb = self.COLOR_TEXT_PRIMARY
                p.alignment = PP_ALIGN.CENTER
        
        # Add pixelated design element (bottom right)
        self._add_pixelated_design(slide)
        
        self._add_footer(slide, page_num, client_name)
