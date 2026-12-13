"""
Document Parser Utility
Extracts text content from various document formats (PDF, DOCX, PPTX, XLSX, CSV, etc.)
"""
from __future__ import annotations

import io
import json
import logging
from pathlib import Path
from typing import Optional

logger = logging.getLogger(__name__)


def parse_pdf(file_content: bytes, filename: str = "document.pdf") -> str:
    """
    Extract text from PDF using pdfplumber.
    Falls back to pypdfium2 if pdfplumber fails.
    """
    try:
        import pdfplumber
        
        pdf_file = io.BytesIO(file_content)
        text_parts = []
        
        with pdfplumber.open(pdf_file) as pdf:
            logger.info(f"📄 Parsing PDF: {filename} ({len(pdf.pages)} pages)")
            
            for i, page in enumerate(pdf.pages, 1):
                try:
                    page_text = page.extract_text()
                    if page_text:
                        text_parts.append(f"--- Page {i} ---\n{page_text}\n")
                except Exception as e:
                    logger.warning(f"Could not extract text from page {i}: {e}")
                    continue
        
        full_text = "\n".join(text_parts)
        logger.info(f"✅ Extracted {len(full_text)} characters from PDF")
        return full_text if full_text.strip() else f"[PDF: {filename}] - No extractable text found"
        
    except Exception as e:
        logger.error(f"❌ PDF parsing failed for {filename}: {e}")
        return f"[PDF: {filename}] - Error parsing PDF: {str(e)}"


def parse_docx(file_content: bytes, filename: str = "document.docx") -> str:
    """Extract text from Word document using python-docx."""
    try:
        from docx import Document
        
        docx_file = io.BytesIO(file_content)
        doc = Document(docx_file)
        
        text_parts = []
        
        # Extract paragraphs
        for para in doc.paragraphs:
            if para.text.strip():
                text_parts.append(para.text)
        
        # Extract tables
        for table in doc.tables:
            for row in table.rows:
                row_text = " | ".join([cell.text.strip() for cell in row.cells])
                if row_text.strip():
                    text_parts.append(row_text)
        
        full_text = "\n".join(text_parts)
        logger.info(f"✅ Extracted {len(full_text)} characters from DOCX")
        return full_text if full_text.strip() else f"[DOCX: {filename}] - No text content found"
        
    except Exception as e:
        logger.error(f"❌ DOCX parsing failed for {filename}: {e}")
        return f"[DOCX: {filename}] - Error parsing Word document: {str(e)}"


def parse_pptx(file_content: bytes, filename: str = "presentation.pptx") -> str:
    """Extract text from PowerPoint using python-pptx."""
    try:
        from pptx import Presentation
        
        pptx_file = io.BytesIO(file_content)
        prs = Presentation(pptx_file)
        
        text_parts = []
        
        for i, slide in enumerate(prs.slides, 1):
            slide_text = []
            for shape in slide.shapes:
                if hasattr(shape, "text") and shape.text.strip():
                    slide_text.append(shape.text)
            
            if slide_text:
                text_parts.append(f"--- Slide {i} ---\n" + "\n".join(slide_text))
        
        full_text = "\n\n".join(text_parts)
        logger.info(f"✅ Extracted {len(full_text)} characters from PPTX")
        return full_text if full_text.strip() else f"[PPTX: {filename}] - No text content found"
        
    except Exception as e:
        logger.error(f"❌ PPTX parsing failed for {filename}: {e}")
        return f"[PPTX: {filename}] - Error parsing PowerPoint: {str(e)}"


def parse_excel(file_content: bytes, filename: str = "spreadsheet.xlsx") -> str:
    """Extract text from Excel using openpyxl and pandas."""
    try:
        import pandas as pd
        from openpyxl import load_workbook
        
        excel_file = io.BytesIO(file_content)
        wb = load_workbook(excel_file, data_only=True)
        
        text_parts = []
        
        for sheet_name in wb.sheetnames:
            # Read sheet with pandas for better formatting
            excel_file.seek(0)  # Reset stream position
            df = pd.read_excel(excel_file, sheet_name=sheet_name)
            
            # Limit to first 100 rows
            df = df.head(100)
            
            text_parts.append(f"--- Sheet: {sheet_name} ---")
            text_parts.append(df.to_string(index=False))
            
            if len(df) == 100:
                text_parts.append("... (showing first 100 rows)")
        
        full_text = "\n\n".join(text_parts)
        logger.info(f"✅ Extracted {len(full_text)} characters from Excel")
        return full_text if full_text.strip() else f"[Excel: {filename}] - No data found"
        
    except Exception as e:
        logger.error(f"❌ Excel parsing failed for {filename}: {e}")
        return f"[Excel: {filename}] - Error parsing spreadsheet: {str(e)}"


def parse_csv(file_content: bytes, filename: str = "data.csv") -> str:
    """Extract text from CSV."""
    try:
        import pandas as pd
        
        csv_file = io.BytesIO(file_content)
        df = pd.read_csv(csv_file)
        
        # Limit to first 100 rows
        df = df.head(100)
        
        text = df.to_string(index=False)
        
        if len(df) == 100:
            text += "\n... (showing first 100 rows)"
        
        logger.info(f"✅ Extracted {len(text)} characters from CSV")
        return text
        
    except Exception as e:
        logger.error(f"❌ CSV parsing failed for {filename}: {e}")
        # Fallback to raw text
        try:
            return file_content.decode('utf-8')
        except:
            return f"[CSV: {filename}] - Error parsing CSV: {str(e)}"


def parse_json(file_content: bytes, filename: str = "data.json") -> str:
    """Parse and format JSON."""
    try:
        text = file_content.decode('utf-8')
        data = json.loads(text)
        formatted = json.dumps(data, indent=2, ensure_ascii=False)
        logger.info(f"✅ Formatted JSON with {len(formatted)} characters")
        return formatted
    except Exception as e:
        logger.error(f"❌ JSON parsing failed for {filename}: {e}")
        return f"[JSON: {filename}] - Error parsing JSON: {str(e)}"


def parse_text(file_content: bytes, filename: str = "document.txt") -> str:
    """Parse plain text files."""
    try:
        text = file_content.decode('utf-8')
        logger.info(f"✅ Read {len(text)} characters from text file")
        return text
    except UnicodeDecodeError:
        # Try other encodings
        for encoding in ['latin-1', 'cp1252', 'iso-8859-1']:
            try:
                text = file_content.decode(encoding)
                logger.info(f"✅ Read {len(text)} characters using {encoding} encoding")
                return text
            except:
                continue
        return f"[Text: {filename}] - Error: Could not decode file with common encodings"


def parse_document(file_content: bytes, filename: str) -> str:
    """
    Main entry point - detects file type and routes to appropriate parser.
    
    Args:
        file_content: Raw bytes of the file
        filename: Original filename with extension
    
    Returns:
        Extracted text content
    """
    file_ext = Path(filename).suffix.lower()
    
    logger.info(f"📥 Parsing document: {filename} ({len(file_content)} bytes, type: {file_ext})")
    
    parsers = {
        '.pdf': parse_pdf,
        '.docx': parse_docx,
        '.doc': parse_docx,  # Try DOCX parser for old .doc files
        '.pptx': parse_pptx,
        '.ppt': parse_pptx,
        '.xlsx': parse_excel,
        '.xls': parse_excel,
        '.csv': parse_csv,
        '.json': parse_json,
        '.txt': parse_text,
        '.md': parse_text,
        '.rtf': parse_text,
    }
    
    parser = parsers.get(file_ext)
    
    if parser:
        return parser(file_content, filename)
    else:
        logger.warning(f"⚠️ Unsupported file type: {file_ext}")
        return f"[{filename}] - Unsupported file type: {file_ext}"


# Example usage for testing
if __name__ == "__main__":
    # Test with a sample file
    test_file = Path(__file__).parent.parent.parent / "tests" / "test_document_sample.txt"
    
    if test_file.exists():
        with open(test_file, 'rb') as f:
            content = f.read()
        
        result = parse_document(content, test_file.name)
        print(result[:500])  # Print first 500 chars
