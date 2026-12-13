"""
HTML Template Placeholder Replacer
Fills in [PLACEHOLDER] tags in HTML templates with actual content
Saves modified HTML files that can be converted to PowerPoint
"""

import os
import re
import shutil
from pathlib import Path
from typing import Dict, List, Any
import logging

logger = logging.getLogger(__name__)


class HTMLTemplateFiller:
    """
    Replaces [PLACEHOLDER] tags in HTML templates with actual content
    """
    
    def __init__(self, templates_dir: str = "SW_HTML"):
        self.templates_dir = Path(templates_dir)
        self.placeholder_pattern = re.compile(r'\[([^\]]+)\]')
    
    def get_template_placeholders(self, template_num: int) -> List[str]:
        """Get all placeholders from a template"""
        template_path = self.templates_dir / f"{template_num}.html"
        
        if not template_path.exists():
            raise FileNotFoundError(f"Template {template_num}.html not found")
        
        with open(template_path, 'r', encoding='utf-8') as f:
            html_content = f.read()
        
        # Find all [PLACEHOLDER] tags
        placeholders = self.placeholder_pattern.findall(html_content)
        return list(set(placeholders))  # Remove duplicates
    
    def fill_template(
        self,
        template_num: int,
        replacements: Dict[str, str],
        output_path: str = None
    ) -> str:
        """
        Fill a template with content
        
        Args:
            template_num: Template number (1-16)
            replacements: Dict mapping placeholder names to replacement text
                         e.g., {"TITLE HERE": "Tax Compliance", "CLIENT NAME": "Company"}
                         For repeated placeholders, use list of values:
                         {"SECTION HEADING": ["Value 1", "Value 2", "Value 3"]}
            output_path: Optional path to save filled HTML
        
        Returns:
            Filled HTML content as string
        """
        template_path = self.templates_dir / f"{template_num}.html"
        
        if not template_path.exists():
            raise FileNotFoundError(f"Template {template_num}.html not found")
        
        # Read template
        with open(template_path, 'r', encoding='utf-8') as f:
            html_content = f.read()
        
        # Replace placeholders
        for placeholder, replacement in replacements.items():
            # Match [PLACEHOLDER] format
            pattern = f"\\[{re.escape(placeholder)}\\]"
            
            # If replacement is a list, replace occurrences one by one
            if isinstance(replacement, list):
                for value in replacement:
                    # Replace only the FIRST occurrence
                    html_content = re.sub(pattern, str(value), html_content, count=1, flags=re.IGNORECASE)
            else:
                # Replace all occurrences with same value
                html_content = re.sub(pattern, str(replacement), html_content, flags=re.IGNORECASE)
        
        # Save if output path provided
        if output_path:
            os.makedirs(os.path.dirname(output_path), exist_ok=True)
            with open(output_path, 'w', encoding='utf-8') as f:
                f.write(html_content)
            logger.info(f"Saved filled template to {output_path}")
        
        return html_content
    
    def fill_multiple_templates(
        self,
        slides_data: List[Dict[str, Any]],
        output_dir: str = "output/filled_html"
    ) -> List[Dict[str, str]]:
        """
        Fill multiple templates for a presentation
        
        Args:
            slides_data: List of dicts with:
                - template_num: Which template to use (1-16)
                - replacements: Dict of placeholder->content mappings
                - slide_number: Slide number in presentation
            output_dir: Where to save filled HTML files
        
        Returns:
            List of dicts with slide_number, template_num, html_path, html_content
        """
        output_path = Path(output_dir)
        output_path.mkdir(parents=True, exist_ok=True)
        
        results = []
        
        for slide_data in slides_data:
            template_num = slide_data.get('template_num')
            replacements = slide_data.get('replacements', {})
            slide_number = slide_data.get('slide_number', 1)
            
            # Fill template
            html_content = self.fill_template(
                template_num=template_num,
                replacements=replacements,
                output_path=None  # Don't save yet
            )
            
            # Save filled HTML
            output_file = output_path / f"slide_{slide_number:02d}_template_{template_num}.html"
            with open(output_file, 'w', encoding='utf-8') as f:
                f.write(html_content)
            
            results.append({
                'slide_number': slide_number,
                'template_num': template_num,
                'html_path': str(output_file),
                'html_content': html_content
            })
            
            logger.info(f"Created slide {slide_number} from template {template_num}")
        
        logger.info(f"Filled {len(results)} templates, saved to {output_dir}")
        return results
    
    def list_all_placeholders(self) -> Dict[int, List[str]]:
        """Get all placeholders from all templates"""
        all_placeholders = {}
        
        for i in range(1, 17):  # Templates 1-16
            try:
                placeholders = self.get_template_placeholders(i)
                all_placeholders[i] = placeholders
            except FileNotFoundError:
                continue
        
        return all_placeholders


# Utility functions
def map_slide_content_to_placeholders(
    slide_title: str,
    slide_content: str,
    slide_bullets: List[str],
    template_num: int,
    client_name: str = "Company Client",
    presentation_date: str = "December 2025"
) -> Dict[str, str]:
    """
    Map slide content to template placeholders
    Returns dict of placeholder->content mappings
    """
    replacements = {
        "TITLE HERE": slide_title,
        "CLIENT NAME": client_name,
        "PRESENTATION DATE": presentation_date,
        "SERVICE CATEGORY": "Tax & Consulting",
        "TAGLINE HERE": slide_content[:100] if slide_content else "",
        "BUSINESS DOMAIN": "Tax Compliance",
    }
    
    # Add bullet points if available
    for i, bullet in enumerate(slide_bullets[:5], 1):
        replacements[f"BULLET {i}"] = bullet
    
    # For content slides, use first paragraph as content
    if slide_content:
        # Split into paragraphs
        paragraphs = [p.strip() for p in slide_content.split('\n\n') if p.strip()]
        if paragraphs:
            replacements["CONTENT HERE"] = paragraphs[0]
            replacements["DESCRIPTION"] = paragraphs[0]
            replacements["TEXT CONTENT"] = paragraphs[0]
    
    return replacements


if __name__ == "__main__":
    # Test the filler
    filler = HTMLTemplateFiller()
    
    # List all placeholders
    print("=" * 80)
    print("PLACEHOLDERS IN TEMPLATES")
    print("=" * 80)
    
    all_placeholders = filler.list_all_placeholders()
    for template_num, placeholders in sorted(all_placeholders.items()):
        print(f"\nTemplate {template_num}:")
        for ph in sorted(placeholders):
            print(f"  - [{ph}]")
