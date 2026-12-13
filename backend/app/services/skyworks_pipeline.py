"""
Skyworks-Style PPT Pipeline
---------------------------
Single unified service that generates complete PowerPoint presentations from prompts.
Supports user-based template style selection.

Flow: User Prompt → AI Slide Planning → Template Selection → HTML Generation → PPT Creation
"""

from __future__ import annotations

import io
import json
import logging
import os
from pathlib import Path
from datetime import datetime
from enum import Enum
from typing import Dict, List, Optional, Any

from pydantic import BaseModel, Field

from app.core.llm_client import chat
from app.services.html_coding_agent import HTMLCodingAgent
from app.services.html_template_catalog import HTMLTemplateCatalog, SlideType
from app.services.hybrid_html_to_ppt_converter import HybridHTMLToPPTConverter
from app.services.native_ppt_generator import NativePPTGenerator

logger = logging.getLogger(__name__)


# -----------------------------------------------------------------------------
# Template Styles (User-Selectable)
# -----------------------------------------------------------------------------
class TemplateStyle(str, Enum):
    """User-selectable presentation styles"""
    PROFESSIONAL = "professional"  # Clean, corporate look
    MODERN = "modern"              # Bold colors, dynamic layouts
    MINIMAL = "minimal"            # Simple, text-focused
    CORPORATE = "corporate"        # Traditional business style
    AUTO = "auto"                  # AI selects based on content
    NATIVE = "native"              # High-performance native generator


class SlideOutline(BaseModel):
    """Individual slide outline from AI planner"""
    title: str
    type: str = "content"  # cover, content, agenda, process, contact
    bullets: List[str] = Field(default_factory=list)
    content: str = ""
    key_points: List[str] = Field(default_factory=list)


class PresentationOutline(BaseModel):
    """Complete presentation outline from AI planner"""
    title: str
    subtitle: str
    slides: List[SlideOutline]


# -----------------------------------------------------------------------------
# Style-to-Template Mapping
# -----------------------------------------------------------------------------
STYLE_TEMPLATES = {
    TemplateStyle.PROFESSIONAL: {
        "cover": [1],
        "content": [3, 4],
        "agenda": [2],
        "process": [9],
        "table": [6, 7, 8],
        "analysis": [11],
        "case_study": [10],
        "team": [12],
        "contact": [15, 16],
    },
    TemplateStyle.MODERN: {
        "cover": [1],
        "content": [3, 4],
        "agenda": [2],
        "process": [9, 14],
        "table": [6, 8],
        "analysis": [11],
        "case_study": [10],
        "team": [12],
        "contact": [15, 16],
    },
    TemplateStyle.MINIMAL: {
        "cover": [1],
        "content": [3],
        "agenda": [2],
        "process": [9],
        "table": [6],
        "analysis": [11],
        "case_study": [10],
        "team": [12],
        "contact": [16],
    },
    TemplateStyle.CORPORATE: {
        "cover": [1],
        "content": [4],
        "agenda": [2],
        "process": [9, 14],
        "table": [6, 7, 8],
        "analysis": [11],
        "case_study": [10],
        "team": [12, 13],
        "contact": [15, 16],
    },
}


class SkyworksPipeline:
    """
    Unified Skyworks-style PPT generation pipeline.
    
    Workflow:
    1. User provides prompt and optional style preference
    2. AI generates slide outline based on prompt
    3. Templates selected based on style and content
    4. HTML generated for each slide
    5. Converted to PowerPoint
    """
    
    def __init__(self):
        self.html_agent = HTMLCodingAgent()
        self.catalog = HTMLTemplateCatalog()
        self.converter = HybridHTMLToPPTConverter()
    
    def generate_from_prompt(
        self,
        prompt: str,
        client_name: str = "Company Client",
        style: TemplateStyle = TemplateStyle.PROFESSIONAL,
        slide_count: int = 8,
        include_agenda: bool = True,
    ) -> io.BytesIO:
        """
        Generate complete PowerPoint from just a prompt.
        
        Args:
            prompt: User's description of what presentation they want
            client_name: Client name for personalization
            style: Template style preference
            slide_count: Target number of slides (approximate)
            include_agenda: Whether to include an agenda slide
            
        Returns:
            BytesIO buffer containing PPTX file
        """
        logger.info(f"[SkyworksPipeline] Starting generation for: {prompt[:50]}...")
        logger.info(f"[SkyworksPipeline] Style: {style}, Target slides: {slide_count}")
        
        # Step 1: Generate slide outline from prompt
        outline = self._generate_outline(prompt, client_name, slide_count, include_agenda)
        logger.info(f"[SkyworksPipeline] Generated {len(outline.slides)} slides")
        
        # [NATIVE ENGINE SWITCH]
        # logic: Use native generator if style is NATIVE or to ensure robustness/speed (as per user request)
        if style == TemplateStyle.NATIVE or True: 
            logger.info("[SkyworksPipeline] Using NativePPTGenerator (High Efficiency Mode)")
            native_gen = NativePPTGenerator()
            # Convert Pydantic models to list of dicts
            slides_data = [slide.dict() for slide in outline.slides]
            ppt_buffer = native_gen.generate(slides_data, client_name)
            return ppt_buffer

        # Step 2: Generate HTML for each slide using templates
        html_slides = self._generate_html_slides(outline, style, client_name)
        logger.info(f"[SkyworksPipeline] Generated HTML for {len(html_slides)} slides")
        
        # Step 3: Convert to PowerPoint
        ppt_buffer = self._convert_to_ppt(html_slides)
        logger.info("[SkyworksPipeline] PPT conversion complete")
        
        return ppt_buffer
    
    def _generate_outline(
        self,
        prompt: str,
        client_name: str,
        slide_count: int,
        include_agenda: bool,
    ) -> PresentationOutline:
        """Use LLM to generate presentation outline from prompt."""
        
        system_prompt = """You are an expert presentation designer for Company, a global professional services firm.
Generate a structured presentation outline based on the user's request.

Output ONLY valid JSON with this structure:
{
    "title": "Presentation Title",
    "subtitle": "Subtitle or tagline",
    "slides": [
        {
            "title": "Slide Title",
            "type": "cover|content|agenda|process|case_study|analysis|team|contact",
            "bullets": ["Bullet 1", "Bullet 2"],
            "content": "Optional longer content text",
            "key_points": ["Key point 1", "Key point 2"]
        }
    ]
}

Slide type guidelines:
- First slide should be type "cover"
- Include "agenda" slide after cover if requested
- Use "process" for methodology/approach slides
- Use "case_study" for success stories
- Use "analysis" for data/insights slides
- Last slide should be type "contact"

Generate professional, Company-style content. Focus on value propositions and clear messaging."""

        user_prompt = f"""Create a presentation for: {prompt}

Client: {client_name}
Target slide count: {slide_count}
Include agenda slide: {include_agenda}

Generate the JSON outline now."""

        try:
            # chat() is synchronous, takes system/user params, returns string directly
            try:
                print(f"[SkyworksPipeline] Generating outline with LLM (model={os.getenv('BASE_MODEL')})...")
                content = chat(
                    system=system_prompt,
                    user=user_prompt,
                    temperature=0.7,
                    json_mode=True,
                )
            except Exception as e:
                print(f"[SkyworksPipeline] LLM call with json_mode=True failed: {e}")
                print(f"[SkyworksPipeline] Retrying without json_mode...")
                # Retry without JSON mode
                content = chat(
                    system=system_prompt,
                    user=user_prompt,
                    temperature=0.7,
                    json_mode=False,
                )
            
            # Extract JSON from markdown blocks if present
            if "```json" in content:
                content = content.split("```json")[1].split("```")[0]
            elif "```" in content:
                content = content.split("```")[1].split("```")[0]
            
            data = json.loads(content.strip())
            
            return PresentationOutline(
                title=data.get("title", "Company Presentation"),
                subtitle=data.get("subtitle", f"Prepared for {client_name}"),
                slides=[SlideOutline(**s) for s in data.get("slides", [])]
            )
            
        except Exception as e:
            import traceback
            traceback.print_exc()
            logger.error(f"[SkyworksPipeline] Outline generation failed: {e}")
            print(f"[SkyworksPipeline] CRITICAL ERROR generating outline: {e}")
            # Return fallback outline
            return self._create_fallback_outline(prompt, client_name)
    
    def _create_fallback_outline(self, prompt: str, client_name: str) -> PresentationOutline:
        """Create basic outline if AI fails."""
        return PresentationOutline(
            title=f"Presentation for {client_name}",
            subtitle="Professional Services Overview",
            slides=[
                SlideOutline(title="Welcome", type="cover"),
                SlideOutline(title="Agenda", type="agenda", bullets=["Overview", "Approach", "Next Steps"]),
                SlideOutline(title="Overview", type="content", bullets=[prompt]),
                SlideOutline(title="Our Approach", type="process", bullets=["Analysis", "Strategy", "Implementation"]),
                SlideOutline(title="Thank You", type="contact"),
            ]
        )
    
    def _generate_html_slides(
        self,
        outline: PresentationOutline,
        style: TemplateStyle,
        client_name: str,
    ) -> List[Dict[str, Any]]:
        """Generate HTML for each slide using appropriate templates."""
        
        html_slides = []
        used_templates = set()
        presentation_date = datetime.now().strftime("%B %Y")
        total_slides = len(outline.slides)
        
        for idx, slide in enumerate(outline.slides):
            # Select template based on style and content
            template_num = self._select_template(
                slide,
                style,
                used_templates,
                is_first=idx == 0,
                is_last=idx == total_slides - 1,
            )
            used_templates.add(template_num)
            
            # Prepare slide data for HTML agent
            slide_data = {
                "slide_number": idx + 1,
                "title": slide.title,
                "content": slide.content or "",
                "bullets": slide.bullets or slide.key_points,
                "type": slide.type,
                "is_cover": idx == 0 or slide.type == "cover",
                "is_last": idx == total_slides - 1,
                "has_table": False,
                "additional_data": {
                    "client_name": client_name,
                    "presentation_date": presentation_date,
                    "presentation_title": outline.title,
                    "presentation_subtitle": outline.subtitle,
                },
            }
            
            # Generate HTML using the coding agent
            try:
                print(f"[DEBUG] Generating HTML for slide {idx+1} (Type: {slide.type}, Template: {template_num})...")
                
                # Create debug output dir
                debug_dir = Path("latest_run_html")
                debug_dir.mkdir(exist_ok=True)
                
                html_result = self.html_agent.generate_slide_html(
                    slide_data, 
                    template_num=template_num,
                    output_dir=str(debug_dir)  # Save debug files!
                )
                
                # Check if HTML is empty or invalid
                if not html_result.get("html"):
                    print(f"[ERROR] Generated HTML is empty for slide {idx+1}!")
                else:
                    print(f"[DEBUG] HTML generated successfully ({len(html_result['html'])} chars)")
                
                html_slides.append({
                    "html": html_result["html"],
                    "template_used": html_result["template_used"],
                    "template_name": html_result.get("template_name", f"Template {template_num}"),
                    "slide_title": slide.title,
                })
            except Exception as e:
                print(f"[ERROR] Failed to generate HTML for slide {idx+1}: {e}")
                # Fallback to basic data so pipeline doesn't crash, but it will lack the HTML background
                html_slides.append({
                    "html": "", 
                    "template_used": template_num, 
                    "error": str(e),
                    "slide_title": slide.title
                })

            logger.info(f"[SkyworksPipeline] Slide {idx + 1}: '{slide.title}' → Template {template_num}")
        
        return html_slides
    
    def _select_template(
        self,
        slide: SlideOutline,
        style: TemplateStyle,
        used_templates: set,
        is_first: bool,
        is_last: bool,
    ) -> int:
        """Select template based on style preference and slide content."""
        import random
        
        # Get style mapping (default to professional if AUTO)
        style_map = STYLE_TEMPLATES.get(style, STYLE_TEMPLATES[TemplateStyle.PROFESSIONAL])
        
        # Determine slide category
        slide_type = slide.type.lower()
        title_lower = slide.title.lower()
        
        # Map slide type to template category
        if is_first or slide_type == "cover":
            category = "cover"
        elif is_last or "thank" in title_lower or slide_type == "contact":
            category = "contact"
        elif slide_type == "agenda" or "agenda" in title_lower:
            category = "agenda"
        elif slide_type == "process" or any(w in title_lower for w in ["methodology", "approach", "process"]):
            category = "process"
        elif slide_type == "case_study" or "case" in title_lower:
            category = "case_study"
        elif slide_type == "analysis" or any(w in title_lower for w in ["analysis", "impact", "assessment"]):
            category = "analysis"
        elif slide_type == "team" or any(w in title_lower for w in ["team", "people", "culture"]):
            category = "team"
        elif slide_type == "table":
            category = "table"
        else:
            category = "content"
        
        # Get candidate templates for this category
        candidates = style_map.get(category, style_map.get("content", [3]))
        
        # Avoid repeating templates if possible
        available = [t for t in candidates if t not in used_templates]
        if not available:
            available = candidates
        
        return random.choice(available)
    
    def _convert_to_ppt(self, html_slides: List[Dict[str, Any]]) -> io.BytesIO:
        """Convert HTML slides to PowerPoint."""
        
        prs = self.converter.create_presentation_from_html(html_slides, template_path=None)
        
        buffer = io.BytesIO()
        prs.save(buffer)
        buffer.seek(0)
        
        return buffer
    
    def get_available_styles(self) -> List[Dict[str, str]]:
        """Return list of available template styles for frontend."""
        return [
            {
                "id": TemplateStyle.PROFESSIONAL.value,
                "name": "Professional",
                "description": "Clean, corporate look with structured layouts"
            },
            {
                "id": TemplateStyle.MODERN.value,
                "name": "Modern",
                "description": "Bold colors and dynamic visual elements"
            },
            {
                "id": TemplateStyle.MINIMAL.value,
                "name": "Minimal",
                "description": "Simple, text-focused with clean design"
            },
            {
                "id": TemplateStyle.CORPORATE.value,
                "name": "Corporate",
                "description": "Traditional business presentation style"
            },
            {
                "id": TemplateStyle.AUTO.value,
                "name": "Auto",
                "description": "AI selects style based on your content"
            },
        ]


# Convenience function for direct usage
async def generate_ppt_from_prompt(
    prompt: str,
    client_name: str = "Company Client",
    style: str = "professional",
    slide_count: int = 8,
) -> io.BytesIO:
    """
    Quick helper to generate PPT from prompt.
    
    Example:
        ppt = await generate_ppt_from_prompt(
            "Transfer Pricing best practices presentation",
            client_name="ACME Corp",
            style="modern"
        )
    """
    pipeline = SkyworksPipeline()
    style_enum = TemplateStyle(style) if style in [s.value for s in TemplateStyle] else TemplateStyle.PROFESSIONAL
    return await pipeline.generate_from_prompt(prompt, client_name, style_enum, slide_count)
