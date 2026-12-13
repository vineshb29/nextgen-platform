"""
Agentic HTML Renderer API
Stage 4 of the agentic PPT pipeline - converts finalized slides to HTML
"""

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field
from typing import List, Optional, Dict
import logging

from app.services.html_coding_agent import HTMLCodingAgent

logger = logging.getLogger(__name__)
router = APIRouter()


class FinalizedSlide(BaseModel):
    """Input: Finalized slide from Stage 3"""
    slide_number: int
    type: str  # cover, section_header, bullets, table, chart, two_column
    title: str
    content: str
    bullets: Optional[List[str]] = []
    table_data: Optional[Dict] = None
    chart_data: Optional[Dict] = None
    notes: Optional[str] = None


class HTMLSlide(BaseModel):
    """Output: HTML-rendered slide"""
    slide_number: int
    html: str
    html_path: Optional[str] = None  # Path to saved HTML file
    template_used: int
    template_name: str
    placeholders_filled: int
    original_type: str


class HTMLRenderRequest(BaseModel):
    """Request to render finalized slides as HTML"""
    finalized_slides: List[FinalizedSlide]
    client_name: Optional[str] = "Client"
    presentation_date: Optional[str] = None
    output_dir: Optional[str] = None  # Directory to save filled HTML files


class HTMLRenderResponse(BaseModel):
    """Response with HTML slides"""
    html_slides: List[HTMLSlide]
    total_slides: int
    output_directory: Optional[str] = None  # Directory where HTML files were saved
    preview_url: Optional[str] = None
    metadata: Dict = Field(default_factory=dict)


@router.post("/render-html", response_model=HTMLRenderResponse)
async def render_html_slides(request: HTMLRenderRequest):
    """
    Stage 4: Render finalized slides as HTML using template catalog
    
    Takes finalized slides from Stage 3 and converts them to HTML
    using the 16 HTML templates with AI-powered template selection
    and placeholder filling
    """
    try:
        logger.info(f"Starting HTML rendering for {len(request.finalized_slides)} slides")
        
        # Initialize HTML coding agent
        agent = HTMLCodingAgent()
        
        # Convert finalized slides to format for agent
        slide_data_list = []
        for slide in request.finalized_slides:
            slide_data = {
                "slide_number": slide.slide_number,  # Add slide number
                "title": slide.title,
                "content": slide.content,
                "bullets": slide.bullets or [],
                "type": slide.type,
                "is_cover": slide.slide_number == 1,
                "is_last": slide.slide_number == len(request.finalized_slides),
                "has_table": slide.table_data is not None,
                "has_chart": slide.chart_data is not None,
                "additional_data": {
                    "client_name": request.client_name,
                    "presentation_date": request.presentation_date or "March 2025",
                    "table_data": slide.table_data,
                    "chart_data": slide.chart_data,
                    "notes": slide.notes
                }
            }
            slide_data_list.append(slide_data)
        
        # Generate HTML for all slides (with optional output directory)
        logger.info("Generating HTML with AI coding agent...")
        html_results = agent.generate_presentation_html(slide_data_list, output_dir=request.output_dir)
        
        # Convert to response format
        html_slides = []
        for idx, result in enumerate(html_results):
            html_slides.append(HTMLSlide(
                slide_number=result['slide_number'],
                html=result['html'],
                html_path=result.get('html_path'),  # Include saved file path
                template_used=result['template_used'],
                template_name=result['template_name'],
                placeholders_filled=result['placeholders_filled'],
                original_type=request.finalized_slides[idx].type
            ))
        
        logger.info(f"Successfully rendered {len(html_slides)} HTML slides")
        
        # Generate metadata
        metadata = {
            "templates_used": list(set(slide.template_used for slide in html_slides)),
            "template_distribution": {
                f"template_{slide.template_used}": 1 
                for slide in html_slides
            },
            "total_placeholders_filled": sum(slide.placeholders_filled for slide in html_slides),
            "client_name": request.client_name,
            "presentation_date": request.presentation_date
        }
        
        return HTMLRenderResponse(
            html_slides=html_slides,
            total_slides=len(html_slides),
            output_directory=request.output_dir,
            metadata=metadata
        )
    
    except Exception as e:
        logger.error(f"Error rendering HTML slides: {str(e)}", exc_info=True)
        raise HTTPException(
            status_code=500,
            detail=f"Failed to render HTML slides: {str(e)}"
        )


@router.get("/templates")
async def list_templates():
    """
    List all available HTML templates with their characteristics
    """
    try:
        agent = HTMLCodingAgent()
        templates = agent.catalog.get_all_templates()
        
        return {
            "total_templates": len(templates),
            "templates": [
                {
                    "number": num,
                    "name": info["name"],
                    "type": info["type"],
                    "description": info["description"],
                    "placeholder_count": len(set(info["placeholders"])),
                    "features": info["features"],
                    "best_for": info["best_for"]
                }
                for num, info in templates.items()
            ]
        }
    except Exception as e:
        logger.error(f"Error listing templates: {str(e)}", exc_info=True)
        raise HTTPException(
            status_code=500,
            detail=f"Failed to list templates: {str(e)}"
        )


@router.post("/preview-slide")
async def preview_single_slide(
    slide: FinalizedSlide,
    template_num: Optional[int] = None,
    client_name: str = "Client"
):
    """
    Preview a single slide with a specific template (for testing)
    """
    try:
        agent = HTMLCodingAgent()
        
        slide_data = {
            "title": slide.title,
            "content": slide.content,
            "bullets": slide.bullets or [],
            "type": slide.type,
            "additional_data": {
                "client_name": client_name,
                "table_data": slide.table_data,
                "chart_data": slide.chart_data
            }
        }
        
        result = agent.generate_slide_html(slide_data, template_num)
        
        return {
            "html": result["html"],
            "template_used": result["template_used"],
            "template_name": result["template_name"],
            "placeholders_filled": result["placeholders_filled"],
            "mapping": result.get("mapping", {})
        }
    
    except Exception as e:
        logger.error(f"Error previewing slide: {str(e)}", exc_info=True)
        raise HTTPException(
            status_code=500,
            detail=f"Failed to preview slide: {str(e)}"
        )
