"""
PDF Export API endpoint for conversation export with LLM summarization.
"""
import asyncio
import logging
import re
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from io import BytesIO
from pathlib import Path
from typing import List, Dict, Any

from fastapi import APIRouter, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, PageBreak, Table, TableStyle
from reportlab.lib.enums import TA_LEFT, TA_CENTER, TA_JUSTIFY
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.lib.utils import ImageReader
import markdown
import os

from app.services.pipeline import run_pipeline

logger = logging.getLogger(__name__)

router = APIRouter()

# Thread pool for running sync pipeline in async context
_executor = ThreadPoolExecutor(max_workers=2)

# Tax memo template-inspired palette
COMPANY_BLUE = colors.HexColor("#2A8FBD")
COMPANY_DARK_GRAY = colors.HexColor("#333333")
COMPANY_LIGHT_GRAY = colors.HexColor("#F5F5F5")
COMPANY_BLACK = colors.HexColor("#000000")

# Preferred font family (falls back to Helvetica if not available)
FONT_FAMILY = "Helvetica"
FONT_FAMILY_BOLD = "Helvetica-Bold"
FONT_FAMILY_ITALIC = "Helvetica-Oblique"
FONT_FAMILY_BOLD_ITALIC = "Helvetica-BoldOblique"


def register_calibri_fonts() -> None:
    """Register Calibri fonts if available (matches Tax Memo template)."""
    windows_dir = Path(os.environ.get("WINDIR", "C:\\Windows"))
    fonts_dir = windows_dir / "Fonts"
    font_map = {
        "Calibri": fonts_dir / "calibri.ttf",
        "Calibri-Bold": fonts_dir / "calibrib.ttf",
        "Calibri-Italic": fonts_dir / "calibrii.ttf",
        "Calibri-BoldItalic": fonts_dir / "calibriz.ttf",
    }

    registered_any = False
    for font_name, font_path in font_map.items():
        if font_path.exists():
            try:
                pdfmetrics.registerFont(TTFont(font_name, str(font_path)))
                registered_any = True
            except Exception:
                continue

    if registered_any:
        global FONT_FAMILY, FONT_FAMILY_BOLD, FONT_FAMILY_ITALIC, FONT_FAMILY_BOLD_ITALIC
        FONT_FAMILY = "Calibri"
        FONT_FAMILY_BOLD = "Calibri-Bold"
        FONT_FAMILY_ITALIC = "Calibri-Italic"
        FONT_FAMILY_BOLD_ITALIC = "Calibri-BoldItalic"


class Message(BaseModel):
    """Single message in conversation"""
    id: str
    role: str
    content: str
    timestamp: str = None


class ExportRequest(BaseModel):
    """Request model for PDF export"""
    conversation: List[Message]
    domain: str = "General"
    title: str = None


def get_logo_path() -> Path:
    """Get path to Company logo"""
    # Try multiple possible locations, prioritizing company-transparent.png
    possible_paths = [
        Path(__file__).parent.parent.parent.parent.parent / "frontend" / "logos" / "company-transparent.png",
        Path(__file__).parent.parent.parent.parent.parent / "company logo.png",
        Path(__file__).parent.parent.parent.parent / "frontend" / "logos" / "company-transparent.png",
        Path(__file__).parent.parent.parent.parent / "company logo.png",
        Path("frontend/logos/company-transparent.png"),
        Path("company logo.png"),
    ]
    
    for path in possible_paths:
        if path.exists():
            logger.info(f"Found Company logo at: {path}")
            return path
    
    logger.warning("Company logo not found, PDF will be generated without logo")
    return None


def get_footer_pattern_path() -> Path | None:
    """Get path to the Tax Memo footer pattern image."""
    possible_paths = [
        Path(__file__).resolve().parent.parent / "assets" / "tax-memo-footer.png",
        Path("backend/app/assets/tax-memo-footer.png"),
    ]

    for path in possible_paths:
        if path.exists():
            return path

    return None


def create_custom_styles():
    """Create custom paragraph styles for PDF"""
    register_calibri_fonts()
    styles = getSampleStyleSheet()
    
    # Title style (matches tax memo template - black, centered)
    styles.add(ParagraphStyle(
        name='CustomTitle',
        parent=styles['Heading1'],
        fontSize=18,
        textColor=COMPANY_BLACK,
        spaceAfter=30,
        alignment=TA_CENTER,
        fontName=FONT_FAMILY_BOLD
    ))
    
    # Heading style (Company blue)
    styles.add(ParagraphStyle(
        name='CustomHeading',
        parent=styles['Heading2'],
        fontSize=14,
        textColor=COMPANY_BLUE,
        spaceAfter=12,
        spaceBefore=12,
        fontName=FONT_FAMILY_BOLD
    ))
    
    # Body text (Calibri 11)
    styles.add(ParagraphStyle(
        name='CustomBody',
        parent=styles['BodyText'],
        fontSize=11,
        textColor=COMPANY_BLACK,
        spaceAfter=8,
        alignment=TA_JUSTIFY,
        leading=14,
        fontName=FONT_FAMILY
    ))
    
    # Message styles
    styles.add(ParagraphStyle(
        name='UserMessage',
        parent=styles['BodyText'],
        fontSize=11,
        textColor=COMPANY_BLACK,
        leftIndent=20,
        spaceAfter=8,
        fontName=FONT_FAMILY_BOLD
    ))
    
    styles.add(ParagraphStyle(
        name='AssistantMessage',
        parent=styles['BodyText'],
        fontSize=11,
        textColor=COMPANY_BLACK,
        leftIndent=20,
        spaceAfter=12,
        leading=12,
        fontName=FONT_FAMILY
    ))
    
    return styles


def draw_tax_memo_decorations(canvas, doc):
    """Draw header logo and footer pattern + page number."""
    canvas.saveState()
    page_width, page_height = doc.pagesize

    # Header logo (top right)
    logo_path = get_logo_path()
    if logo_path and logo_path.exists():
        try:
            logo = ImageReader(str(logo_path))
            iw, ih = logo.getSize()
            logo_width = 1.3 * inch
            logo_height = logo_width * ih / iw
            x = page_width - doc.rightMargin - logo_width + 0.2 * inch
            y = page_height - logo_height - 0.15 * inch
            canvas.drawImage(logo, x, y, width=logo_width, height=logo_height, mask='auto')
        except Exception as e:
            logger.warning(f"Could not draw header logo: {e}")

    # Footer pattern (bottom right)
    footer_pattern_path = get_footer_pattern_path()
    if footer_pattern_path and footer_pattern_path.exists():
        try:
            pattern = ImageReader(str(footer_pattern_path))
            pw, ph = pattern.getSize()
            pattern_width = 3.9 * inch
            pattern_height = pattern_width * ph / pw
            x = page_width - doc.rightMargin - pattern_width
            y = 0.35 * inch
            canvas.drawImage(pattern, x, y, width=pattern_width, height=pattern_height, mask='auto')
        except Exception as e:
            logger.warning(f"Could not draw footer pattern: {e}")

    # Footer page number (bottom right)
    try:
        canvas.setFont(FONT_FAMILY, 9)
        page_text = f"Company | {canvas.getPageNumber()}"
        text_x = page_width - doc.rightMargin
        text_y = 0.55 * inch
        canvas.setFillColor(COMPANY_BLACK)
        canvas.drawRightString(text_x, text_y, page_text)
    except Exception as e:
        logger.warning(f"Could not draw footer text: {e}")

    canvas.restoreState()


async def generate_summary(conversation: List[Message], domain: str = "Tax") -> str:
    """
    Generate executive summary of conversation using LLM.
    Ensures the return value is always a string (unwrapping tuple if needed).
    """
    # Build conversation text
    conv_text = "\n\n".join([
        f"{msg.role.upper()}: {msg.content}"
        for msg in conversation
    ])

    summary_prompt = f"""You are an expert at analyzing and summarizing professional conversations. 

Analyze the following conversation and provide a comprehensive executive summary with the following sections:

1. **Executive Summary**: A brief 2-3 sentence overview of the conversation
2. **Key Topics Discussed**: Bullet points of main topics (3-5 items)
3. **Key Insights & Recommendations**: Important findings and actionable recommendations
4. **Next Steps**: Suggested actions or follow-up items (if applicable)

Format your response in clear sections with headers. Be concise but thorough.

CONVERSATION:
{conv_text}

SUMMARY:"""

    try:
        loop = asyncio.get_event_loop()

        result = await loop.run_in_executor(
            _executor,
            run_pipeline,
            summary_prompt,  # query
            "",  # files_context
            [{"inputs": {"question": "Summarize"}, "outputs": {"answer": "I'll help with that."}}],
            False,  # stream
            domain,
            None
        )

        # -----------------------------
        # FIX: ensure summary is string
        # -----------------------------
        if isinstance(result, tuple):
            # (text, metadata) is the typical output
            summary = result[0]
        else:
            summary = result

        # Coerce to str (protects against unexpected types)
        return str(summary)

    except Exception as e:
        logger.error(f"Error generating summary: {e}")
        return """**Executive Summary**
This conversation covered various topics and queries with the Company Brain assistant.

**Key Topics Discussed**
- User queries and assistant responses
- Information exchange and problem solving

**Key Insights & Recommendations**
- Continued engagement with Company Brain for professional assistance
- Documentation of conversation for future reference

**Next Steps**
- Review conversation details below
- Follow up on any pending items discussed"""
    """
    Generate executive summary of conversation using LLM.
    
    Args:
        conversation: List of messages in the conversation
        domain: Domain for routing LLM call
        
    Returns:
        Formatted summary text
    """
    # Build conversation text
    conv_text = "\n\n".join([
        f"{msg.role.upper()}: {msg.content}"
        for msg in conversation
    ])
    
    # Summary prompt
    summary_prompt = f"""You are an expert at analyzing and summarizing professional conversations. 

Analyze the following conversation and provide a comprehensive executive summary with the following sections:

1. **Executive Summary**: A brief 2-3 sentence overview of the conversation
2. **Key Topics Discussed**: Bullet points of main topics (3-5 items)
3. **Key Insights & Recommendations**: Important findings and actionable recommendations
4. **Next Steps**: Suggested actions or follow-up items (if applicable)

Format your response in clear sections with headers. Be concise but thorough.

CONVERSATION:
{conv_text}

SUMMARY:"""
    
    try:
        # Use existing pipeline to generate summary (run in executor since it's sync)
        loop = asyncio.get_event_loop()
        summary = await loop.run_in_executor(
            _executor,
            run_pipeline,
            summary_prompt,  # query
            "",  # files_context
            [{"inputs": {"question": "Summarize"}, "outputs": {"answer": "I'll help with that."}}],  # chat_history
            False,  # stream
            domain,  # domain
            None  # persona
        )
        return summary
    except Exception as e:
        logger.error(f"Error generating summary: {e}")
        # Fallback summary
        return """**Executive Summary**
This conversation covered various topics and queries with the Company Brain assistant.

**Key Topics Discussed**
- User queries and assistant responses
- Information exchange and problem solving

**Key Insights & Recommendations**
- Continued engagement with Company Brain for professional assistance
- Documentation of conversation for future reference

**Next Steps**
- Review conversation details below
- Follow up on any pending items discussed"""


def parse_markdown_to_flowables(text: str, styles) -> List:
    """
    Parse markdown text and convert to ReportLab flowables.
    Handles headers, bold, italic, lists, code blocks, tables, and paragraphs.
    """
    flowables = []
    
    # Split into lines for processing
    lines = text.split('\n')
    i = 0
    current_list_items = []
    in_code_block = False
    code_lines = []
    current_table_rows = []
    in_table = False
    
    def flush_table():
        """Helper to flush accumulated table rows with smart column sizing and word wrapping"""
        nonlocal current_table_rows, in_table
        if current_table_rows and len(current_table_rows) > 0:
            try:
                # Process each cell through inline markdown to clean Unicode and apply formatting
                processed_rows = []
                for row in current_table_rows:
                    processed_row = [process_inline_markdown(cell) for cell in row]
                    processed_rows.append(processed_row)
                
                # Smart column width calculation based on content length
                num_cols = len(processed_rows[0]) if processed_rows else 1
                available_width = 6.5 * inch  # Leave margins
                
                # Calculate relative widths based on average content length per column
                col_lengths = [0] * num_cols
                for row in processed_rows:
                    for col_idx, cell in enumerate(row):
                        if col_idx < num_cols:
                            # Count length, with bonus weight for header row
                            weight = 1.2 if processed_rows.index(row) == 0 else 1.0
                            col_lengths[col_idx] = max(col_lengths[col_idx], len(cell) * weight)
                
                # Normalize to percentages, with minimum width constraints
                total_length = sum(col_lengths) if sum(col_lengths) > 0 else num_cols
                col_widths = []
                min_width = 0.8 * inch  # Minimum column width
                
                for length in col_lengths:
                    proportion = length / total_length
                    width = max(min_width, available_width * proportion)
                    col_widths.append(width)
                
                # Normalize if total exceeds available width
                total_width = sum(col_widths)
                if total_width > available_width:
                    scale_factor = available_width / total_width
                    col_widths = [w * scale_factor for w in col_widths]
                
                # Wrap cells in Paragraph objects with word wrapping enabled
                table_data = []
                for i, row in enumerate(processed_rows):
                    table_row = []
                    for cell in row:
                        # Use appropriate style for header vs data rows
                        if i == 0:
                            # Header row - centered, bold, white text
                            para = Paragraph(
                                f'<b>{cell}</b>',
                                ParagraphStyle(
                                    'TableHeader',
                                    parent=styles['CustomBody'],
                                    fontSize=9,
                                    textColor=colors.white,
                                    alignment=TA_CENTER,
                                    leading=11,
                                    wordWrap='CJK',  # Enable word wrapping
                                )
                            )
                        else:
                            # Data row - left-aligned with word wrapping
                            para = Paragraph(
                                cell,
                                ParagraphStyle(
                                    'TableCell',
                                    parent=styles['CustomBody'],
                                    fontSize=8,
                                    alignment=TA_LEFT,
                                    leading=10,
                                    wordWrap='CJK',  # Enable word wrapping
                                )
                            )
                        table_row.append(para)
                    table_data.append(table_row)
                
                table = Table(table_data, colWidths=col_widths, repeatRows=1)
                table.setStyle(TableStyle([
                    # Header row styling
                    ('BACKGROUND', (0, 0), (-1, 0), COMPANY_BLUE),
                    ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
                    
                    # Padding - slightly reduced for better fit
                    ('TOPPADDING', (0, 0), (-1, -1), 6),
                    ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
                    ('LEFTPADDING', (0, 0), (-1, -1), 8),
                    ('RIGHTPADDING', (0, 0), (-1, -1), 8),
                    
                    # Borders
                    ('GRID', (0, 0), (-1, -1), 1, colors.HexColor('#cccccc')),
                    ('LINEBELOW', (0, 0), (-1, 0), 2, COMPANY_BLUE),
                    
                    # Alignment - top alignment for better readability with wrapped text
                    ('VALIGN', (0, 0), (-1, -1), 'TOP'),
                    
                    # Alternating row colors
                    ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.HexColor('#f8f9fa')]),
                ]))
                flowables.append(Spacer(1, 0.1*inch))
                flowables.append(table)
                flowables.append(Spacer(1, 0.2*inch))
            except Exception as e:
                logger.warning(f"Could not create table: {e}")
                # Fallback: try to add content as regular paragraphs
                for row in current_table_rows:
                    flowables.append(Paragraph(' | '.join(row), styles['CustomBody']))
        current_table_rows = []
        in_table = False
    
    while i < len(lines):
        line = lines[i]
        stripped = line.strip()
        
        # Handle code blocks
        if stripped.startswith('```'):
            flush_table()
            if in_code_block:
                # End code block
                if code_lines:
                    code_text = '\n'.join(code_lines)
                    # Escape HTML entities
                    code_text = code_text.replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')
                    code_text = code_text.replace('\n', '<br/>')
                    flowables.append(Paragraph(
                        f'<font name="Courier" size="8" color="#555555" backColor="#f5f5f5">{code_text}</font>',
                        styles['CustomBody']
                    ))
                    flowables.append(Spacer(1, 0.1*inch))
                code_lines = []
                in_code_block = False
            else:
                in_code_block = True
            i += 1
            continue
        
        if in_code_block:
            code_lines.append(line)
            i += 1
            continue
        
        # Handle markdown tables (| col1 | col2 |)
        if '|' in stripped and stripped.count('|') >= 2:
            # Check if it's a table separator line (|---|---|)
            if re.match(r'^\|[\s\-:]+\|', stripped):
                in_table = True
                i += 1
                continue
            
            # Parse table row
            cells = [cell.strip() for cell in stripped.split('|')]
            cells = [c for c in cells if c]  # Remove empty cells from edges
            
            if cells:
                in_table = True
                current_table_rows.append(cells)
                i += 1
                continue
        
        # If we were in a table but this line isn't part of it, flush the table
        if in_table and '|' not in stripped:
            flush_table()
        
        if not stripped:
            # Empty line - flush list items and table
            flush_table()
            if current_list_items:
                current_list_items = []
            i += 1
            continue
        
        # Headers
        if stripped.startswith('###'):
            flush_table()
            current_list_items = []  # Reset list
            text_content = stripped[3:].strip()
            text_content = process_inline_markdown(text_content)
            flowables.append(Spacer(1, 0.1*inch))
            flowables.append(Paragraph(
                f'<b><font color="#{COMPANY_BLUE.hexval()[2:]}">{text_content}</font></b>',
                styles['CustomBody']
            ))
        elif stripped.startswith('##'):
            flush_table()
            current_list_items = []  # Reset list
            text_content = stripped[2:].strip()
            text_content = process_inline_markdown(text_content)
            flowables.append(Spacer(1, 0.15*inch))
            flowables.append(Paragraph(
                f'<b><font color="#{COMPANY_BLUE.hexval()[2:]}" size="12">{text_content}</font></b>',
                styles['CustomBody']
            ))
        elif stripped.startswith('#'):
            flush_table()
            current_list_items = []  # Reset list
            text_content = stripped[1:].strip()
            text_content = process_inline_markdown(text_content)
            flowables.append(Spacer(1, 0.2*inch))
            flowables.append(Paragraph(
                f'<b><font color="#{COMPANY_BLUE.hexval()[2:]}" size="14">{text_content}</font></b>',
                styles['CustomHeading']
            ))
        # Bold headers (for summary sections)
        elif stripped.startswith('**') and stripped.endswith('**') and len(stripped) > 4:
            flush_table()
            current_list_items = []  # Reset list
            text_content = stripped[2:-2]
            flowables.append(Spacer(1, 0.15*inch))
            flowables.append(Paragraph(
                f'<b><font color="#{COMPANY_BLUE.hexval()[2:]}">{text_content}</font></b>',
                styles['CustomBody']
            ))
        # List items - use dash instead of bullet
        elif stripped.startswith('- ') or stripped.startswith('• ') or stripped.startswith('* '):
            flush_table()
            item_text = stripped[2:].strip()
            # Process inline formatting
            item_text = process_inline_markdown(item_text)
            # Use dash instead of bullet character to avoid encoding issues
            flowables.append(Paragraph(
                f'<para leftIndent="20">- {item_text}</para>',
                styles['CustomBody']
            ))
        elif re.match(r'^\d+\.\s', stripped):
            flush_table()
            match = re.match(r'^(\d+)\.\s+(.+)$', stripped)
            if match:
                num, item_text = match.groups()
                item_text = process_inline_markdown(item_text)
                # Add numbered item directly
                flowables.append(Paragraph(
                    f'<para leftIndent="20">{num}. {item_text}</para>',
                    styles['CustomBody']
                ))
        # Block quotes (> text)
        elif stripped.startswith('>'):
            flush_table()
            quote_text = stripped[1:].strip()
            quote_text = process_inline_markdown(quote_text)
            flowables.append(Paragraph(
                f'<i><font color="#666666">{quote_text}</font></i>',
                styles['CustomBody']
            ))
        # Regular paragraph
        else:
            flush_table()
            # Flush list if we were in one
            if current_list_items:
                current_list_items = []
            # Process inline formatting
            text_content = process_inline_markdown(stripped)
            flowables.append(Paragraph(text_content, styles['CustomBody']))
        
        i += 1
    
    # Flush any remaining table
    flush_table()
    
    return flowables


def process_inline_markdown(text: str) -> str:
    """Process inline markdown formatting like bold, italic, code."""
    # Replace special markdown characters BEFORE any HTML processing
    # This preserves hyphens and other punctuation
    
    # Ensure text is properly decoded as UTF-8
    if isinstance(text, bytes):
        text = text.decode('utf-8', errors='replace')
    
    # Replace problematic Unicode characters that may not render well
    # Keep hyphens and dashes as-is (they're ASCII-safe)
    replacements = {
        '\u2022': '-',  # bullet point → dash
        '\u2011': '-',  # non-breaking hyphen → dash
        '\u2012': '-',  # figure dash → dash
        '\u2013': '-',  # en dash → dash
        '\u2014': '-',  # em dash → dash
        '\u2015': '-',  # horizontal bar → dash
        '\u2026': '...',  # ellipsis → three dots
        '\u201c': '"',  # left double quote
        '\u201d': '"',  # right double quote
        '\u2018': "'",  # left single quote
        '\u2019': "'",  # right single quote
        '\u02BC': "'",  # modifier letter apostrophe
        '\u00AD': '',   # soft hyphen (invisible) → empty
        '\u2010': '-',  # hyphen → dash
    }
    
    for unicode_char, replacement in replacements.items():
        text = text.replace(unicode_char, replacement)
    
    # Additional cleanup: replace any remaining problematic characters
    # This catches any Unicode hyphens/dashes we might have missed
    import unicodedata
    
    # Normalize text to handle composed characters
    text = unicodedata.normalize('NFKC', text)
    
    # Replace any character in the "Dash Punctuation" or "Connector Punctuation" categories
    cleaned_text = []
    for char in text:
        category = unicodedata.category(char)
        # Replace various dash and punctuation categories with ASCII equivalents
        if category == 'Pd':  # Dash punctuation (includes all types of dashes/hyphens)
            cleaned_text.append('-')
        elif category == 'Pc':  # Connector punctuation
            cleaned_text.append('_')
        elif ord(char) > 127 and category in ('Po', 'Ps', 'Pe'):  # Other punctuation, quotes
            # Replace common problematic punctuation
            if char in "'`´''":
                cleaned_text.append("'")
            elif char in '""«»':
                cleaned_text.append('"')
            else:
                cleaned_text.append(char)
        else:
            cleaned_text.append(char)
    
    text = ''.join(cleaned_text)
    
    # Bold (**text** or __text__)
    text = re.sub(r'\*\*(.+?)\*\*', r'<b>\1</b>', text)
    text = re.sub(r'__(.+?)__', r'<b>\1</b>', text)
    
    # Italic (*text* or _text_)
    text = re.sub(r'\*(.+?)\*', r'<i>\1</i>', text)
    text = re.sub(r'_(.+?)_', r'<i>\1</i>', text)
    
    # Inline code (`code`)
    text = re.sub(r'`(.+?)`', r'<font name="Courier" color="#333333">\1</font>', text)
    
    # Links [text](url) - just show text
    text = re.sub(r'\[(.+?)\]\(.+?\)', r'\1', text)
    
    return text


def create_pdf(
    conversation: List[Message],
    summary: str,
    domain: str,
    title: str = None
) -> BytesIO:
    """
    Create PDF document from conversation with summary.
    
    Args:
        conversation: List of messages
        summary: Generated summary text
        domain: Domain/category of conversation
        title: Optional custom title
        
    Returns:
        BytesIO buffer containing PDF
    """
    buffer = BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=letter,
        rightMargin=72,
        leftMargin=72,
        topMargin=90,
        bottomMargin=72,
    )
    
    # Container for PDF elements
    story = []
    styles = create_custom_styles()
    
    # Title
    pdf_title = title or "Company Brain Conversation Export"
    story.append(Paragraph(pdf_title, styles['CustomTitle']))
    story.append(Spacer(1, 0.2*inch))
    
    # Metadata table
    export_date = datetime.now().strftime("%B %d, %Y at %I:%M %p")
    metadata = [
        ['Export Date:', export_date],
        ['Domain:', domain],
        ['Messages:', str(len(conversation))]
    ]
    
    metadata_table = Table(metadata, colWidths=[1.5*inch, 4*inch])
    metadata_table.setStyle(TableStyle([
        ('TEXTCOLOR', (0, 0), (-1, -1), COMPANY_BLACK),
        ('FONTNAME', (0, 0), (0, -1), FONT_FAMILY_BOLD),
        ('FONTNAME', (1, 0), (1, -1), FONT_FAMILY),
        ('FONTSIZE', (0, 0), (-1, -1), 11),
        ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
        ('VALIGN', (0, 0), (-1, -1), 'TOP'),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#BFBFBF')),
        ('TOPPADDING', (0, 0), (-1, -1), 4),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
        ('LEFTPADDING', (0, 0), (-1, -1), 6),
        ('RIGHTPADDING', (0, 0), (-1, -1), 6),
    ]))
    
    story.append(metadata_table)
    story.append(Spacer(1, 0.3*inch))
    
    # Horizontal line
    story.append(Table([['']], colWidths=[6.5*inch], rowHeights=[2]))
    story.append(Spacer(1, 0.1*inch))
    
    # Summary section
    story.append(Paragraph("Conversation Summary", styles['CustomHeading']))
    story.append(Spacer(1, 0.1*inch))
    
    # Parse and add summary with proper markdown rendering
    summary_flowables = parse_markdown_to_flowables(summary, styles)
    story.extend(summary_flowables)
    
    story.append(Spacer(1, 0.3*inch))
    
    # Page break before conversation
    story.append(PageBreak())
    
    # Full conversation transcript
    story.append(Paragraph("Full Conversation Transcript", styles['CustomHeading']))
    story.append(Spacer(1, 0.2*inch))
    
    for i, msg in enumerate(conversation):
        # Role header
        role_style = 'UserMessage' if msg.role == 'user' else 'AssistantMessage'
        role_display = "You" if msg.role == 'user' else "Company Brain"
        role_color = COMPANY_BLACK
        
        story.append(Paragraph(
            f"<b><font color='#{role_color.hexval()[2:]}'>{role_display}:</font></b>",
            styles[role_style]
        ))
        
        # Message content - parse markdown properly
        content_flowables = parse_markdown_to_flowables(msg.content, styles)
        story.extend(content_flowables)
        story.append(Spacer(1, 0.15*inch))
        
        # Add subtle separator between messages
        if i < len(conversation) - 1:
            story.append(Table([['']], colWidths=[6.5*inch], rowHeights=[1]))
            story.append(Spacer(1, 0.1*inch))
    
    # Footer text
    story.append(Spacer(1, 0.3*inch))
    story.append(Paragraph(
        "<i>This document was automatically generated by Company Brain. "
        "For questions or concerns, please contact your Company representative.</i>",
        styles['CustomBody']
    ))
    
    # Build PDF
    doc.build(story, onFirstPage=draw_tax_memo_decorations, onLaterPages=draw_tax_memo_decorations)
    buffer.seek(0)
    
    return buffer


@router.post("/export-conversation")
async def export_conversation(request: ExportRequest):
    """
    Export conversation to PDF with AI-generated summary.
    
    Args:
        request: Export request containing conversation and metadata
        
    Returns:
        StreamingResponse with PDF file
    """
    try:
        logger.info(f"Generating PDF export for {len(request.conversation)} messages")
        
        # Generate summary using LLM
        summary = await generate_summary(request.conversation, request.domain)
        
        # Create PDF
        pdf_buffer = create_pdf(
            conversation=request.conversation,
            summary=summary,
            domain=request.domain,
            title=request.title
        )
        
        # Generate filename
        timestamp = datetime.now().strftime("%Y-%m-%d")
        filename = f"COMPANY_Brain_Conversation_{timestamp}.pdf"
        
        logger.info(f"PDF export generated successfully: {filename}")
        
        return StreamingResponse(
            pdf_buffer,
            media_type="application/pdf",
            headers={
                "Content-Disposition": f"attachment; filename={filename}"
            }
        )
        
    except Exception as e:
        logger.error(f"Error generating PDF export: {e}", exc_info=True)
        raise HTTPException(
            status_code=500,
            detail=f"Failed to generate PDF export: {str(e)}"
        )
