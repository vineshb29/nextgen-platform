
import io
from datetime import datetime
from typing import List, Dict, Any, Optional

from pptx import Presentation
from pptx.util import Inches, Pt
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR

class NativePPTGenerator:
    """
    High-performance native PowerPoint generator using python-pptx.
    Recreates "Skyworks" styling (Dark Blue, Glassmorphism) using native shapes.
    No HTML, No Browser, No Playwright.
    """
    
    # Brand Colors
    COLOR_DARK_BLUE = RGBColor(27, 42, 74)      # #1b2a4a
    COLOR_COMPANY_BLUE = RGBColor(42, 143, 189)     # #2a8fbd
    COLOR_COMPANY_GREEN = RGBColor(63, 143, 90)    # #3f8f5a
    COLOR_WHITE = RGBColor(255, 255, 255)
    COLOR_GRAY_TEXT = RGBColor(220, 220, 220)
    
    def __init__(self):
        self.prs = Presentation()
        # Set 16:9 aspect ratio
        self.prs.slide_width = Inches(13.333)
        self.prs.slide_height = Inches(7.5)
        
    def generate(self, slides_data: List[Dict[str, Any]], client_name: str = "Client") -> io.BytesIO:
        """
        Generate complete PPTX from slide data.
        """
        presentation_date = datetime.now().strftime("%B %Y")
        
        for i, slide_data in enumerate(slides_data):
            slide_type = slide_data.get("type", "content").lower()
            is_cover = (i == 0)
            
            if is_cover:
                self._add_cover_slide(slide_data, client_name, presentation_date)
            elif slide_type == "agenda":
                self._add_agenda_slide(slide_data, client_name)
            elif slide_type == "process" or "plan" in slide_data.get("title", "").lower():
                self._add_process_slide(slide_data, client_name)
            elif slide_type == "contact" or "contact" in slide_data.get("title", "").lower():
                 self._add_contact_slide(slide_data)
            else:
                self._add_content_slide(slide_data, client_name)
                
        output = io.BytesIO()
        self.prs.save(output)
        output.seek(0)
        return output

    def _setup_slide_background(self, slide):
        """Apply the Skyworks Dark Blue theme with ambient gradient effects"""
        # 1. Dark Blue Background
        background = slide.background
        fill = background.fill
        fill.solid()
        fill.fore_color.rgb = self.COLOR_DARK_BLUE
        
        # 2. Ambient Gradient (Large transparent circle)
        # Top-right blue glow
        shape = slide.shapes.add_shape(
            MSO_SHAPE.OVAL, 
            Inches(8), Inches(-3), Inches(10), Inches(10)
        )
        shape.fill.solid()
        shape.fill.fore_color.rgb = self.COLOR_COMPANY_BLUE
        shape.fill.transparency = 0.92
        shape.line.fill.background() # No line
        
        # Bottom-left subtle glow
        shape2 = slide.shapes.add_shape(
            MSO_SHAPE.OVAL, 
            Inches(-2), Inches(5), Inches(6), Inches(6)
        )
        shape2.fill.solid()
        shape2.fill.fore_color.rgb = self.COLOR_COMPANY_BLUE
        shape2.fill.transparency = 0.95
        shape2.line.fill.background()

    def _add_logo(self, slide):
        """Add Company logo matching the HTML template design - white card with colored squares"""
        logo_x = Inches(11.0)
        logo_y = Inches(0.25)
        
        # White background card (rounded rectangle)
        logo_bg = slide.shapes.add_shape(
            MSO_SHAPE.ROUNDED_RECTANGLE, 
            logo_x, logo_y, Inches(1.8), Inches(0.55)
        )
        logo_bg.fill.solid()
        logo_bg.fill.fore_color.rgb = self.COLOR_WHITE
        logo_bg.fill.transparency = 0.1  # Slightly transparent
        logo_bg.line.fill.background()  # No border
        
        # Colored squares: gray, green, blue
        square_colors = [
            RGBColor(138, 143, 148),  # Gray #8a8f94
            self.COLOR_COMPANY_GREEN,     # Green #3f8f5a
            self.COLOR_COMPANY_BLUE       # Blue #2a8fbd
        ]
        square_x = logo_x + Inches(0.15)
        for i, color in enumerate(square_colors):
            sq = slide.shapes.add_shape(
                MSO_SHAPE.RECTANGLE, 
                square_x + Inches(i * 0.18), logo_y + Inches(0.18),
                Inches(0.15), Inches(0.15)
            )
            sq.fill.solid()
            sq.fill.fore_color.rgb = color
            sq.line.fill.background()
        
        # Company text (dark on white background)
        company_box = slide.shapes.add_textbox(logo_x + Inches(0.75), logo_y + Inches(0.1), Inches(0.9), Inches(0.4))
        company_p = company_box.text_frame.paragraphs[0]
        company_p.text = "Company"
        company_p.font.size = Pt(18)
        company_p.font.bold = True
        company_p.font.color.rgb = RGBColor(51, 51, 51)  # Dark text #333
        company_p.font.name = "Arial"

    def _add_footer(self, slide, client_name, page_num):
        """Add consistent footer"""
        textbox = slide.shapes.add_textbox(Inches(0.5), Inches(7.1), Inches(12.33), Inches(0.3))
        p = textbox.text_frame.paragraphs[0]
        p.text = f"{page_num}  |  {client_name}  |  {datetime.now().strftime('%B %Y')}"
        p.font.name = "Arial"
        p.font.size = Pt(9)
        p.font.color.rgb = self.COLOR_GRAY_TEXT
        
    def _add_glass_panel(self, slide, left, top, width, height, transparency=0.92):
        """Add a glassmorphism-style panel"""
        shape = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, left, top, width, height)
        shape.fill.solid()
        shape.fill.fore_color.rgb = self.COLOR_WHITE
        shape.fill.transparency = transparency
        shape.line.color.rgb = self.COLOR_WHITE
        shape.line.transparency = 0.8
        shape.line.width = Pt(0.75)
        return shape

    def _add_cover_slide(self, data, client_name, date):
        slide = self.prs.slides.add_slide(self.prs.slide_layouts[6])
        self._setup_slide_background(slide)
        
        # ========== HEADER BAR (TYPE, DEPARTMENT, DATE, FOCUS) ==========
        header_y = Inches(0.3)
        header_height = Inches(0.5)
        metadata_fields = [
            ("TYPE", "Regulatory Compliance"),
            ("DEPARTMENT", client_name),
            ("DATE", date),
            ("FOCUS", "Tax Compliance"),
        ]
        
        field_width = Inches(2.2)
        start_x = Inches(0.8)
        for i, (label, value) in enumerate(metadata_fields):
            x_pos = start_x + field_width * i
            
            # Label (small, gray)
            lbl_box = slide.shapes.add_textbox(x_pos, header_y, field_width, Inches(0.2))
            lbl_p = lbl_box.text_frame.paragraphs[0]
            lbl_p.text = label
            lbl_p.font.size = Pt(9)
            lbl_p.font.color.rgb = self.COLOR_GRAY_TEXT
            lbl_p.font.name = "Arial"
            
            # Value (bold, white)
            val_box = slide.shapes.add_textbox(x_pos, header_y + Inches(0.2), field_width, Inches(0.25))
            val_p = val_box.text_frame.paragraphs[0]
            val_p.text = value
            val_p.font.size = Pt(11)
            val_p.font.bold = True
            val_p.font.color.rgb = self.COLOR_WHITE
            val_p.font.name = "Arial"
        
        # ========== Company LOGO (with colored dots) ==========
        # Dots before Company
        dot_colors = [self.COLOR_COMPANY_BLUE, self.COLOR_COMPANY_GREEN, RGBColor(255, 102, 0)]  # Blue, Green, Orange
        logo_x = Inches(11.0)
        for j, color in enumerate(dot_colors):
            dot = slide.shapes.add_shape(MSO_SHAPE.OVAL, logo_x + Inches(j * 0.2), Inches(0.4), Inches(0.15), Inches(0.15))
            dot.fill.solid()
            dot.fill.fore_color.rgb = color
            dot.line.fill.background()
        
        # Company text
        company_box = slide.shapes.add_textbox(Inches(11.6), Inches(0.3), Inches(1), Inches(0.4))
        company_p = company_box.text_frame.paragraphs[0]
        company_p.text = "Company"
        company_p.font.size = Pt(18)
        company_p.font.bold = True
        company_p.font.color.rgb = self.COLOR_WHITE
        company_p.font.name = "Arial"
        
        # ========== MAIN TITLE ==========
        title_box = slide.shapes.add_textbox(Inches(0.8), Inches(2.0), Inches(11.5), Inches(1.5))
        tf = title_box.text_frame
        tf.word_wrap = True
        p = tf.paragraphs[0]
        p.text = data.get("title", "Presentation Title")
        p.font.name = "Arial"
        p.font.size = Pt(42)
        p.font.bold = True
        p.font.color.rgb = self.COLOR_WHITE
        
        # ========== SUBTITLE ==========
        subtitle_text = data.get("content", "") or f"Ensuring {client_name} compliance readiness and strategic decision-making"
        sub_box = slide.shapes.add_textbox(Inches(0.8), Inches(3.5), Inches(11.5), Inches(0.6))
        sub_p = sub_box.text_frame.paragraphs[0]
        sub_p.text = subtitle_text[:120]  # Limit length
        sub_p.font.name = "Arial"
        sub_p.font.size = Pt(16)
        sub_p.font.color.rgb = self.COLOR_COMPANY_BLUE
        
        # ========== TAG BADGES ==========
        tags = data.get("bullets", []) or ["Regulatory Reporting", "Governance & Risk", "Operational Model Design"]
        tag_colors = [self.COLOR_COMPANY_BLUE, self.COLOR_COMPANY_GREEN, RGBColor(100, 100, 100)]
        tag_x = Inches(0.8)
        tag_y = Inches(4.3)
        
        for i, tag in enumerate(tags[:4]):  # Max 4 tags
            tag_width = Inches(2.2)
            
            # Tag background (rounded rectangle)
            tag_shape = slide.shapes.add_shape(
                MSO_SHAPE.ROUNDED_RECTANGLE, 
                tag_x + (Inches(2.4) * i), tag_y, tag_width, Inches(0.4)
            )
            tag_shape.fill.solid()
            tag_shape.fill.fore_color.rgb = tag_colors[i % len(tag_colors)]
            tag_shape.fill.transparency = 0.3
            tag_shape.line.color.rgb = tag_colors[i % len(tag_colors)]
            tag_shape.line.width = Pt(1)
            
            # Tag text
            tag_txt = slide.shapes.add_textbox(tag_x + (Inches(2.4) * i) + Inches(0.4), tag_y + Inches(0.08), Inches(1.8), Inches(0.3))
            tag_p = tag_txt.text_frame.paragraphs[0]
            tag_p.text = str(tag)[:25]  # Limit length
            tag_p.font.size = Pt(10)
            tag_p.font.color.rgb = self.COLOR_WHITE
            tag_p.font.name = "Arial"
        
        # ========== FOOTER ==========
        footer_box = slide.shapes.add_textbox(Inches(0.5), Inches(6.9), Inches(1), Inches(0.3))
        footer_p = footer_box.text_frame.paragraphs[0]
        footer_p.text = "1"
        footer_p.font.size = Pt(10)
        footer_p.font.color.rgb = self.COLOR_GRAY_TEXT
        
        # Bottom-right branding
        brand_box = slide.shapes.add_textbox(Inches(10.5), Inches(6.9), Inches(2.5), Inches(0.3))
        brand_p = brand_box.text_frame.paragraphs[0]
        brand_p.text = f"{client_name} | Company"
        brand_p.font.size = Pt(10)
        brand_p.font.color.rgb = self.COLOR_GRAY_TEXT
        brand_p.alignment = PP_ALIGN.RIGHT

    def _add_agenda_slide(self, data, client_name):
        slide = self.prs.slides.add_slide(self.prs.slide_layouts[6])
        self._setup_slide_background(slide)
        self._add_logo(slide)
        self._add_footer(slide, client_name, "2")
        
        # Title
        tbox = slide.shapes.add_textbox(Inches(0.8), Inches(0.8), Inches(10), Inches(1))
        p = tbox.text_frame.paragraphs[0]
        p.text = data.get("title", "Agenda")
        p.font.name = "Arial"
        p.font.size = Pt(32)
        p.font.bold = True
        p.font.color.rgb = self.COLOR_WHITE
        
        # Agenda Items using Cards
        bullets = data.get("bullets", [])
        start_y = 2.0
        
        for i, item in enumerate(bullets):
            # Glass card for each item
            y_pos = Inches(start_y + (i * 1.2))
            self._add_glass_panel(slide, Inches(1.5), y_pos, Inches(10), Inches(0.9), transparency=0.90)
            
            # Number circle
            circle = slide.shapes.add_shape(MSO_SHAPE.OVAL, Inches(1.7), y_pos + Inches(0.2), Inches(0.5), Inches(0.5))
            circle.fill.solid()
            circle.fill.fore_color.rgb = self.COLOR_COMPANY_BLUE
            circle.line.fill.background()
            
            cp = circle.text_frame.paragraphs[0]
            cp.text = str(i + 1)
            cp.font.size = Pt(14)
            cp.font.bold = True
            cp.alignment = PP_ALIGN.CENTER
            
            # Text
            txt = slide.shapes.add_textbox(Inches(2.4), y_pos + Inches(0.25), Inches(8), Inches(0.5))
            tp = txt.text_frame.paragraphs[0]
            tp.text = str(item)
            tp.font.size = Pt(16)
            tp.font.bold = True
            tp.font.color.rgb = self.COLOR_WHITE

    def _add_content_slide(self, data, client_name):
        slide = self.prs.slides.add_slide(self.prs.slide_layouts[6])
        self._setup_slide_background(slide)
        self._add_logo(slide)
        
        # Header
        tbox = slide.shapes.add_textbox(Inches(0.5), Inches(0.5), Inches(11), Inches(1))
        p = tbox.text_frame.paragraphs[0]
        p.text = data.get("title", "Topic")
        p.font.name = "Arial"
        p.font.size = Pt(32)
        p.font.bold = True
        p.font.color.rgb = self.COLOR_WHITE
        
        # Main Content Glass Panel
        self._add_glass_panel(slide, Inches(0.5), Inches(1.8), Inches(12.33), Inches(4.8))
        
        # Content Text
        cbox = slide.shapes.add_textbox(Inches(0.8), Inches(2.0), Inches(11.7), Inches(4.4))
        tf = cbox.text_frame
        tf.word_wrap = True
        
        # Intro Text if exists
        content_text = data.get("content", "")
        if content_text:
            p = tf.add_paragraph()
            p.text = content_text[:300] # Limit length
            p.font.size = Pt(16)
            p.font.color.rgb = self.COLOR_WHITE
            p.space_after = Pt(20)
            
        # Bullets
        bullets = data.get("bullets", [])
        for b in bullets:
            p = tf.add_paragraph()
            p.text = b
            p.font.size = Pt(14)
            p.font.color.rgb = self.COLOR_GRAY_TEXT
            p.level = 0
            p.space_after = Pt(10)

    def _add_process_slide(self, data, client_name):
        """For 30-60-90 Day Plans or Timelines"""
        slide = self.prs.slides.add_slide(self.prs.slide_layouts[6])
        self._setup_slide_background(slide)
        self._add_logo(slide)
        
        # Title
        tbox = slide.shapes.add_textbox(Inches(0.5), Inches(0.5), Inches(11), Inches(1))
        p = tbox.text_frame.paragraphs[0]
        p.text = data.get("title", "Process Overview")
        p.font.name = "Arial"
        p.font.size = Pt(32)
        p.font.bold = True
        p.font.color.rgb = self.COLOR_WHITE
        
        bullets = data.get("bullets", [])
        # Create a horizontal process flow
        # Try to fit up to 4 items horizontally
        
        count = len(bullets)
        if count == 0: count = 1
        width = 12.0 / count
        width = min(width, 3.5) # Max width
        gap = 0.2
        start_x = (13.333 - (count * width + (count-1)*gap)) / 2
        
        for i, item in enumerate(bullets):
            x_pos = Inches(start_x + i * (width + gap))
            
            # Process Card
            self._add_glass_panel(slide, x_pos, Inches(2.5), Inches(width), Inches(3.5), transparency=0.90)
            
            # Step Number
            circle = slide.shapes.add_shape(MSO_SHAPE.OVAL, x_pos + Inches(0.2), Inches(2.7), Inches(0.4), Inches(0.4))
            circle.fill.solid()
            circle.fill.fore_color.rgb = self.COLOR_COMPANY_GREEN
            circle.line.fill.background()
            
            cp = circle.text_frame.paragraphs[0]
            cp.text = str(i + 1)
            cp.font.size = Pt(11)
            cp.alignment = PP_ALIGN.CENTER
            
            # Text
            dbox = slide.shapes.add_textbox(x_pos + Inches(0.2), Inches(3.2), Inches(width - 0.4), Inches(2.5))
            tf = dbox.text_frame
            tf.word_wrap = True
            p = tf.paragraphs[0]
            p.text = str(item)
            p.font.size = Pt(14)
            p.font.color.rgb = self.COLOR_WHITE
            p.alignment = PP_ALIGN.CENTER

    def _add_contact_slide(self, data):
        slide = self.prs.slides.add_slide(self.prs.slide_layouts[6])
        self._setup_slide_background(slide)
        self._add_logo(slide)
        
        # Center Contact Info
        self._add_glass_panel(slide, Inches(4), Inches(2.5), Inches(5.33), Inches(2.5), transparency=0.85)
        
        tbox = slide.shapes.add_textbox(Inches(4.2), Inches(3.0), Inches(5), Inches(1.5))
        tf = tbox.text_frame
        p = tf.paragraphs[0]
        p.text = "Thank You"
        p.font.size = Pt(40)
        p.font.bold = True
        p.font.color.rgb = self.COLOR_WHITE
        p.alignment = PP_ALIGN.CENTER
        
        p2 = tf.add_paragraph()
        p2.text = "Contact us for more details."
        p2.font.size = Pt(14)
        p2.font.color.rgb = self.COLOR_COMPANY_BLUE
        p2.alignment = PP_ALIGN.CENTER
