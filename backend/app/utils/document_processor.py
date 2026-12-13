"""
Document processing utilities for Knowledge Hub
Handles text extraction from various file formats and chunking
"""
import logging
from typing import List, Tuple
from pathlib import Path
import re

logger = logging.getLogger(__name__)


def extract_text_from_file(file_path: str, file_type: str) -> str:
    """
    Extract text from various document formats
    
    Args:
        file_path: Path to the document file
        file_type: File extension (pdf, docx, pptx, txt, etc.)
    
    Returns:
        Extracted text as string
    """
    file_type = file_type.lower().lstrip('.')
    
    try:
        if file_type == 'txt':
            return _extract_from_txt(file_path)
        elif file_type == 'pdf':
            return _extract_from_pdf(file_path)
        elif file_type in ['docx', 'doc']:
            return _extract_from_docx(file_path)
        elif file_type in ['pptx', 'ppt']:
            return _extract_from_pptx(file_path)
        elif file_type in ['csv', 'xlsx', 'xls']:
            return _extract_from_spreadsheet(file_path, file_type)
        else:
            logger.warning(f"Unsupported file type: {file_type}, treating as text")
            return _extract_from_txt(file_path)
    except Exception as e:
        logger.error(f"Error extracting text from {file_path}: {e}")
        raise ValueError(f"Failed to extract text from {file_type} file: {str(e)}")


def _extract_from_txt(file_path: str) -> str:
    """Extract text from plain text file"""
    with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
        return f.read()


def _extract_from_pdf(file_path: str) -> str:
    """Extract text from PDF file"""
    # Fast path: PyPDF2 is materially quicker on text-native PDFs.
    fast_text = ""
    try:
        import PyPDF2

        text_parts = []
        with open(file_path, 'rb') as f:
            pdf_reader = PyPDF2.PdfReader(f)
            for page_num, page in enumerate(pdf_reader.pages):
                try:
                    text = page.extract_text()
                    if text and text.strip():
                        text_parts.append(text)
                except Exception as e:
                    logger.warning(f"Failed to extract text from page {page_num}: {e}")

        fast_text = "\n\n".join(text_parts).strip()
        if fast_text and len(fast_text) >= 800:
            return fast_text
    except ImportError:
        logger.warning("PyPDF2 not available for fast PDF extraction path.")

    # Fallback path: robust parser stack (pdfplumber path)
    try:
        from app.utils.document_parser import parse_document

        with open(file_path, "rb") as f:
            content = f.read()
        text = parse_document(content, Path(file_path).name)
        if text and text.strip() and "No extractable text found" not in text:
            return text.strip()
    except Exception as e:
        logger.warning(f"Robust PDF parser failed for {file_path}: {e}")

    # Last-resort fallback: return whatever fast extraction produced.
    if fast_text:
        return fast_text

    raise ValueError("No extractable text could be recovered from PDF.")


def _extract_from_docx(file_path: str) -> str:
    """Extract text from DOCX file"""
    try:
        from docx import Document
        # Resolve to absolute path to be extremely robust on Windows
        abs_path = Path(file_path).resolve()
        with open(abs_path, 'rb') as f:
            doc = Document(f)
            text_parts = []
            
            # Extract paragraphs
            for para in doc.paragraphs:
                if para.text.strip():
                    text_parts.append(para.text)
            
            # Extract tables
            for table in doc.tables:
                for row in table.rows:
                    row_text = " | ".join(cell.text.strip() for cell in row.cells)
                    if row_text.strip():
                        text_parts.append(row_text)
            
            return "\n\n".join(text_parts)
    except ImportError:
        raise ImportError("python-docx is required for DOCX processing. Install with: pip install python-docx")


def _extract_from_pptx(file_path: str) -> str:
    """Extract text from PPTX file"""
    try:
        from pptx import Presentation
        abs_path = Path(file_path).resolve()
        with open(abs_path, 'rb') as f:
            prs = Presentation(f)
            text_parts = []
            
            for slide_num, slide in enumerate(prs.slides, 1):
                slide_text = [f"--- Slide {slide_num} ---"]
                
                for shape in slide.shapes:
                    if hasattr(shape, "text") and shape.text.strip():
                        slide_text.append(shape.text.strip())
                
                if len(slide_text) > 1:  # More than just the header
                    text_parts.append("\n".join(slide_text))
            
            return "\n\n".join(text_parts)
    except ImportError:
        raise ImportError("python-pptx is required for PPTX processing. Install with: pip install python-pptx")


def _extract_from_spreadsheet(file_path: str, file_type: str) -> str:
    """Extract text from CSV/XLSX/XLS file"""
    try:
        import pandas as pd
        abs_path = Path(file_path).resolve()

        if file_type == "csv":
            with open(abs_path, 'r', encoding='utf-8', errors='ignore') as f:
                df = pd.read_csv(f, dtype=str, keep_default_na=False)
                return df.to_csv(index=False)

        with open(abs_path, 'rb') as f:
            sheets = pd.ExcelFile(f)
            text_parts = []
            for sheet_name in sheets.sheet_names:
                df = sheets.parse(sheet_name=sheet_name, dtype=str, keep_default_na=False)
                text_parts.append(f"--- Sheet: {sheet_name} ---")
                text_parts.append(df.to_csv(index=False))
            return "\n\n".join(text_parts)
    except ImportError:
        raise ImportError("pandas and openpyxl are required for Excel processing. Install with: pip install pandas openpyxl")


def chunk_text(text: str, chunk_size: int = 1000, overlap: int = 200) -> List[Tuple[str, int, int]]:
    """
    Split text into overlapping chunks for embedding
    
    Args:
        text: Full text to chunk
        chunk_size: Target size of each chunk in characters
        overlap: Number of overlapping characters between chunks
    
    Returns:
        List of tuples: (chunk_text, start_pos, end_pos)
    """
    if not text or not text.strip():
        return []
    
    # Clean and normalize text
    text = _clean_text(text)
    
    chunks = []
    start = 0
    text_length = len(text)
    
    while start < text_length:
        # Calculate end position
        end = start + chunk_size
        
        # If not at the end, try to break at sentence boundary
        if end < text_length:
            # Look for sentence endings within the last 200 chars of the chunk
            search_start = max(start, end - 200)
            sentence_end = _find_sentence_boundary(text, search_start, end)
            if sentence_end > start:
                end = sentence_end
        else:
            end = text_length
        
        chunk = text[start:end].strip()
        if chunk:
            chunks.append((chunk, start, end))
        
        # Move start position with overlap
        start = end - overlap if end < text_length else text_length
        
        # Prevent infinite loop
        if start >= text_length:
            break
    
    return chunks


def _clean_text(text: str) -> str:
    """Clean and normalize text"""
    # Remove excessive whitespace
    text = re.sub(r'\s+', ' ', text)
    # Remove control characters except newlines
    text = re.sub(r'[\x00-\x08\x0B-\x0C\x0E-\x1F\x7F]', '', text)
    return text.strip()


def _find_sentence_boundary(text: str, start: int, end: int) -> int:
    """Find the nearest sentence boundary before the end position"""
    # Look for sentence endings: . ! ? followed by space or newline
    sentence_endings = ['. ', '.\n', '! ', '!\n', '? ', '?\n']
    
    search_text = text[start:end]
    best_pos = -1
    
    for ending in sentence_endings:
        pos = search_text.rfind(ending)
        if pos > best_pos:
            best_pos = pos
    
    if best_pos > 0:
        return start + best_pos + 1  # +1 to include the punctuation
    
    # If no sentence boundary found, try to break at paragraph
    newline_pos = search_text.rfind('\n')
    if newline_pos > 0:
        return start + newline_pos
    
    # Last resort: break at word boundary
    space_pos = search_text.rfind(' ')
    if space_pos > 0:
        return start + space_pos
    
    # No good boundary found, use original end
    return end


def estimate_token_count(text: str) -> int:
    """
    Rough estimation of token count
    (More accurate would use tiktoken, but this is a simple approximation)
    """
    # Rough estimate: ~4 characters per token for English text
    return len(text) // 4


def get_file_type(filename: str) -> str:
    """Extract file extension from filename"""
    return Path(filename).suffix.lstrip('.').lower()
