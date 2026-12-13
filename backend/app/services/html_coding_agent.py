"""  
HTML Coding Agent
AI-powered service for selecting templates and filling placeholders
"""

import re
import math
import logging
from pathlib import Path
from typing import Dict, List, Optional

from app.core import llm_client
from .html_template_catalog import HTMLTemplateCatalog, SlideType
from .html_template_filler import HTMLTemplateFiller

logger = logging.getLogger(__name__)


class HTMLCodingAgent:
    """
    AI coding agent that:
    1. Selects the best HTML template for each slide
    2. Intelligently maps slide content to template placeholders
    3. Generates filled HTML for preview
    """
    
    def __init__(self, api_key: Optional[str] = None):
        self.catalog = HTMLTemplateCatalog()
        self.filler = HTMLTemplateFiller()  # NEW: Use template filler
        self._request_llm_cache: Optional[Dict[str, str]] = None
        if api_key:
            logger.warning(
                "HTMLCodingAgent api_key argument is ignored; shared llm_client runtime owns Azure configuration"
            )
            
        # Fixed path: Templates are in backend/app/Templates/SW_HTML/
        self.template_dir = Path(__file__).parent.parent / "Templates" / "SW_HTML"

    def _chat_for_purpose_cached(
        self,
        *,
        purpose: str,
        system: str,
        user: str,
        temperature: float,
        max_tokens: int,
        json_mode: bool = False,
        cache_key: Optional[str] = None,
    ) -> str:
        if cache_key and self._request_llm_cache is not None and cache_key in self._request_llm_cache:
            return self._request_llm_cache[cache_key]

        result = llm_client.chat_for_purpose(
            purpose=purpose,
            system=system,
            user=user,
            temperature=temperature,
            max_tokens=max_tokens,
            json_mode=json_mode,
        )

        if cache_key and self._request_llm_cache is not None:
            self._request_llm_cache[cache_key] = result
        return result
    
    def generate_slide_html(self, slide_data: Dict, template_num: Optional[int] = None, output_dir: Optional[str] = None) -> Dict:
        """
        Generate filled HTML for a single slide
        
        Args:
            slide_data: Dict with keys like title, content, bullets, type, etc.
            template_num: Optional specific template number (1-16)
            output_dir: Optional directory to save filled HTML files
        
        Returns:
            Dict with html, html_path, template_used, placeholders_filled
        """
        slide_num = slide_data.get('slide_number', 1)
        print(f"\n[HTML CODING AGENT] ====== Slide {slide_num} ======")
        print(f"  Title: '{slide_data.get('title', 'N/A')}'")
        print(f"  Type: '{slide_data.get('type', 'N/A')}'")
        print(f"  Bullets count: {len(slide_data.get('bullets', []))}")
        print(f"  Template dir: {self.template_dir}")
        print(f"  Template dir exists: {self.template_dir.exists()}")
        
        title_lower = str(slide_data.get("title", "")).lower()
        forced_template = None
        if slide_data.get("is_cover"):
            forced_template = 1
        elif slide_data.get("type") == "agenda" or "agenda" in title_lower:
            forced_template = 2
        elif any(word in title_lower for word in ["analysis", "assessment", "impact", "matrix"]):
            forced_template = 11
        elif "contact" in title_lower:
            forced_template = 15
        elif slide_data.get("is_last") or "thank" in title_lower:
            forced_template = 16

        # Select template
        if forced_template is not None:
            template_num = forced_template
            print(f"  Using forced template for slide type: {template_num}")
        elif template_num is None:
            print(f"  No template specified, selecting best...")
            template_num = self._select_best_template(slide_data)
        else:
            print(f"  Using specified template: {template_num}")
        
        # Load template HTML
        print(f"  Loading template {template_num}.html...")
        try:
            template_html = self._load_template(template_num)
            print(f"  ✓ Template loaded ({len(template_html)} chars)")
        except FileNotFoundError as e:
            print(f"  ✗ TEMPLATE NOT FOUND: {e}")
            raise
        
        # Get template info
        template_info = self.catalog.get_template(template_num)
        print(f"  Template name: {template_info['name']}")
        print(f"  Template placeholders: {len(template_info['placeholders'])}")
        
        # Map content to placeholders using LLM
        print(f"  Mapping content to placeholders...")
        placeholder_mapping = self._map_content_to_placeholders(
            slide_data, 
            template_info["placeholders"],
            template_html
        )
        print(f"  ✓ Mapped {len(placeholder_mapping)} placeholders")
        
        # Prepare output path if directory provided
        output_path = None
        if output_dir:
            Path(output_dir).mkdir(parents=True, exist_ok=True)
            output_path = str(Path(output_dir) / f"slide_{slide_num:02d}.html")
            print(f"  Output path: {output_path}")
        
        # Use HTMLTemplateFiller to fill placeholders and save
        print(f"  Filling template...")
        filled_html = self.filler.fill_template(
            template_num=template_num,
            replacements=placeholder_mapping,
            output_path=output_path
        )
        
        # Replace [SLIDE NUMBER] placeholder with actual slide number
        filled_html = filled_html.replace('[SLIDE NUMBER]', str(slide_num))
        
        print(f"  ✓ Generated HTML ({len(filled_html)} chars)")
        print(f"[HTML CODING AGENT] ====== End Slide {slide_num} ======\n")
        
        return {
            "html": filled_html,
            "html_path": output_path,
            "template_used": template_num,
            "template_name": template_info["name"],
            "placeholders_filled": len(placeholder_mapping),
            "mapping": placeholder_mapping
        }

    def select_deck_template(self, deck_context: Dict) -> int:
        """
        Select a single template for the whole deck based on the user request.
        Constrains selection to content-capable templates to avoid cover-only layouts.
        """
        content_templates = [3, 4, 9, 10, 11]

        prompt = f"""You are an expert PowerPoint template selector.
Pick ONE template number from this list: {content_templates}
Use the user's request and deck context to pick the best consistent style for the entire deck.
Return ONLY the number.

DECK CONTEXT:
Title: {deck_context.get('title', '')}
Subtitle: {deck_context.get('subtitle', '')}
User Request: {deck_context.get('message', '')}
Domain: {deck_context.get('domain', '')}
Slide Count: {deck_context.get('slide_count', '')}
"""
        try:
            template_num_str = self._chat_for_purpose_cached(
                purpose="long_generation",
                system="You are an expert PowerPoint template selector.",
                user=prompt,
                max_tokens=50,
                temperature=0.1,
                cache_key=f"deck_template:{prompt}",
            ).strip()
        except Exception as exc:
            logger.warning("Deck template selection LLM failed; using catalog fallback: %s", type(exc).__name__)
            return self.catalog.get_best_template_for_content(deck_context)
        try:
            template_num = int(re.search(r"\d+", template_num_str).group())
            if template_num in content_templates:
                return template_num
        except Exception:
            pass
        return self.catalog.get_best_template_for_content(deck_context)
    
    def _select_best_template(self, slide_data: Dict) -> int:
        """
        Use LLM to select the best template for the slide content
        Falls back to catalog method if LLM is not available
        """
        prompt = f"""You are an expert PowerPoint template selector. Given a slide's content, select the best HTML template number (1-16).

SLIDE DATA:
Title: {slide_data.get('title', 'N/A')}
Content: {slide_data.get('content', 'N/A')[:500]}
Bullets: {slide_data.get('bullets', [])}
Type: {slide_data.get('type', 'N/A')}
Is Cover: {slide_data.get('is_cover', False)}
Has Table: {slide_data.get('has_table', False)}

AVAILABLE TEMPLATES:
1. Cover Slide - Main title with service category and tagline
2. Agenda Slide - 5-item agenda with icons
3. Strategic Highlights - Three-card overview with bullets
4. Key Focus Areas - Three cards with KPI strip
5. Global Presence - Geographic reach and capabilities
6. Service Categories - 6-item service grid
7. Service Focus Areas - Detailed service breakdown
8. Service Capabilities - Comprehensive service listing
9. Methodology/Process - Multi-phase process diagram
10. Case Study - Success story with challenge/approach/results
11. Analysis Matrix - Impact/urgency grid with insights
12. Team & People - People-focused with team values
13. Engagement Approach - Engagement methodology
14. Process Steps - Multi-step engagement process
15. Contact Information - Contact details and location
16. Thank You / Follow Up - Closing slide with next steps

Return ONLY the template number (1-16) that best fits this slide content."""

        try:
            template_num_str = self._chat_for_purpose_cached(
                purpose="long_generation",
                system="You are an expert PowerPoint template selector.",
                user=prompt,
                max_tokens=100,
                temperature=0.1,
                cache_key=f"slide_template:{prompt}",
            ).strip()
        except Exception as exc:
            logger.warning("Slide template selection LLM failed; using catalog fallback: %s", type(exc).__name__)
            return self.catalog.get_best_template_for_content(slide_data)
        
        # Extract number from response
        try:
            template_num = int(re.search(r'\d+', template_num_str).group())
            allowed = {1, 2, 3, 4, 9, 10, 11, 15, 16}
            if template_num in allowed:
                return template_num
        except Exception:
            pass
        
        # Fallback to catalog method
        return self.catalog.get_best_template_for_content(slide_data)
    
    def _load_template(self, template_num: int) -> str:
        """Load HTML template from file"""
        template_path = self.template_dir / f"{template_num}.html"
        if not template_path.exists():
            raise FileNotFoundError(f"Template {template_num}.html not found in {self.template_dir}")
        
        with open(template_path, 'r', encoding='utf-8') as f:
            return f.read()
    
    def _map_content_to_placeholders(
        self, 
        slide_data: Dict, 
        placeholders: List[str],
        template_html: str
    ) -> Dict[str, str]:
        """
        Use LLM to intelligently map slide content to template placeholders
        Handles placeholder name mismatches intelligently
        Falls back to basic mapping if LLM is not available
        """
        print(f"\n[DEBUG] _map_content_to_placeholders called for slide {slide_data.get('slide_number', '?')}")
        
        # Extract ALL placeholders from template (including duplicates)
        all_placeholders = re.findall(r'\[([^\]]+)\]', template_html)
        unique_placeholders = list(dict.fromkeys(all_placeholders))  # Preserve order
        
        print(f"  Total placeholders: {len(all_placeholders)}, Unique: {len(unique_placeholders)}")
        
        print("  [INFO] Calling shared LLM runtime...")
        
        # Format bullets nicely for the prompt
        bullets_list = slide_data.get('bullets', [])
        bullets_formatted = '\n'.join(f"  {i+1}. {bullet}" for i, bullet in enumerate(bullets_list))
        
        # Count repeated placeholders from actual HTML
        placeholder_counts = {}
        for p in all_placeholders:
            placeholder_counts[p] = placeholder_counts.get(p, 0) + 1
        
        # Build placeholder list with counts
        placeholder_list_parts = []
        for p in unique_placeholders[:30]:
            count = placeholder_counts.get(p, 1)
            if count > 1:
                placeholder_list_parts.append(f"- [{p}] (appears {count} times - need {count} different values)")
            else:
                placeholder_list_parts.append(f"- [{p}]")
        placeholder_list = chr(10).join(placeholder_list_parts)
        
        prompt = f"""You are an expert at mapping content to HTML template placeholders. Given slide content and a list of placeholders, create a mapping.

SLIDE CONTENT:
Title: {slide_data.get('title', 'N/A')}
Content: {slide_data.get('content', 'N/A')}
Bullets:
{bullets_formatted if bullets_list else '  (none)'}
Additional Data: {slide_data.get('additional_data', {})}

TEMPLATE PLACEHOLDERS:
{placeholder_list} {f'(and {len(unique_placeholders) - 30} more)' if len(unique_placeholders) > 30 else ''}

CRITICAL INSTRUCTIONS:
1. **REPEATED PLACEHOLDERS REQUIRE ARRAYS**: Any placeholder marked "(appears X times)" MUST have an ARRAY with X different values:
   - [SECTION HEADING] (appears 5 times) → {{{{"SECTION HEADING": ["Value 1", "Value 2", "Value 3", "Value 4", "Value 5"]}}}}
   - [BRIEF DESCRIPTION OF CONTENT] (appears 5 times) → {{{{"BRIEF DESCRIPTION OF CONTENT": ["Desc 1", "Desc 2", "Desc 3", "Desc 4", "Desc 5"]}}}}
   
2. **USE THE ACTUAL BULLET CONTENT** - Map bullets from the list:
   - If 5 [SECTION HEADING] and 5 bullets → use all 5 bullets in order
   - If 5 [BRIEF DESCRIPTION OF CONTENT] → create 5 short descriptions from bullets or content
   - NEVER use the same value twice in an array
   
3. For numbered placeholders like [AGENDA ITEM 1], [AGENDA ITEM 2], use individual mappings:
   {{{{"AGENDA ITEM 1": "First bullet", "AGENDA ITEM 2": "Second bullet"}}}}
   
4. For [CLIENT NAME], use from additional_data
5. For [PRESENTATION DATE], use from additional_data or "December 2025"
6. For [TITLE HERE], use the Title field
7. **EVERY repeated placeholder needs an array** - no exceptions!

EXAMPLES:
Example 1 (multiple repeated placeholders):
Bullets: ["Impact Assessment", "Planning", "Implementation", "Testing", "Launch"]
Template: [SECTION HEADING] appears 5 times, [BRIEF DESCRIPTION] appears 5 times
Response: {{{{"SECTION HEADING": ["Impact Assessment", "Planning", "Implementation", "Testing", "Launch"], "BRIEF DESCRIPTION": ["Evaluate current state", "Design framework", "Execute changes", "Verify results", "Go live"]}}}}

Example 2 (numbered placeholders):
Bullets: ["Impact Assessment", "Planning", "Implementation"]
Template: [AGENDA ITEM 1], [AGENDA ITEM 2], [AGENDA ITEM 3]
Response: {{{{"AGENDA ITEM 1": "Impact Assessment", "AGENDA ITEM 2": "Planning", "AGENDA ITEM 3": "Implementation"}}}}

Return ONLY a valid JSON object (no markdown, no explanation) mapping placeholder names to values (string) or arrays of values (for repeated placeholders):
{{{{"PLACEHOLDER_NAME": "value", "REPEATED_PLACEHOLDER": ["value1", "value2", "value3"]}}}}

Do not include the square brackets in keys.
Your response must be valid JSON that can be parsed directly."""

        try:
            response_text = self._chat_for_purpose_cached(
                purpose="fast_json",
                system="You map slide content to HTML placeholders and return only valid JSON.",
                user=prompt,
                max_tokens=16000,
                temperature=0.1,
                json_mode=True,
                cache_key=f"placeholder_mapping:{prompt}",
            ).strip()
        except Exception as exc:
            print(f"[WARN] LLM placeholder mapping failed, using fallback mapping: {type(exc).__name__}")
            mapping = self._fallback_mapping(slide_data, all_placeholders)
            return self._apply_fixed_placeholders(mapping, template_html, slide_data)
        
        # Debug: Print raw response for debugging
        if any(placeholder_counts[p] > 1 for p in placeholder_counts):
            print("=" * 80)
            print("[LLM] RAW RESPONSE:")
            print("=" * 80)
            print(response_text[:500])
            print("..." if len(response_text) > 500 else "")
            print("=" * 80)
        
        # Extract JSON from response (might be wrapped in markdown)
        json_match = re.search(r'\{.*\}', response_text, re.DOTALL)
        if json_match:
            import json
            try:
                mapping = json.loads(json_match.group())
                
                # Debug: Log the mapping for repeated placeholders
                repeated_placeholders = [p for p in placeholder_counts if placeholder_counts[p] > 1]
                if repeated_placeholders:
                    print(f"\n[WARN] REPEATED PLACEHOLDERS: {repeated_placeholders}")
                    for p in repeated_placeholders:
                        if p in mapping:
                            value = mapping[p]
                            print(f"  [{p}] (appears {placeholder_counts[p]}x) -> type={type(value).__name__}")
                            if isinstance(value, list):
                                print(f"    [OK] Array with {len(value)} values: {value[:3] if len(value) <= 3 else value[:3] + ['...']}")
                            else:
                                print(f"    [ERROR] Should be array but got string: {str(value)[:100]}...")
                else:
                    print("[OK] No repeated placeholders detected")
                
                return self._apply_fixed_placeholders(mapping, template_html, slide_data)
            except json.JSONDecodeError as e:
                print(f"[ERROR] JSON decode error: {e}")
                pass
        
        # Fallback: basic mapping
        print("[WARN] LLM failed to provide valid JSON, using fallback mapping")
        mapping = self._fallback_mapping(slide_data, all_placeholders)
        return self._apply_fixed_placeholders(mapping, template_html, slide_data)
    
    def _fallback_mapping(self, slide_data: Dict, placeholders: List[str]) -> Dict[str, str]:
        """Fallback mapping if LLM fails - uses actual bullet content"""
        mapping = {}
        title = slide_data.get('title', '')
        content = slide_data.get('content', '')
        bullets = slide_data.get('bullets', [])
        additional_data = slide_data.get('additional_data', {})
        
        # Detect repeated placeholders
        placeholder_counts = {}
        for p in placeholders:
            placeholder_counts[p] = placeholder_counts.get(p, 0) + 1
        
        # Get unique placeholders
        unique_placeholders = list(dict.fromkeys(placeholders))
        
        # Counter for distributing bullets across similar placeholders
        phase_counter = 0
        item_counter = 0
        description_counter = 0
        section_counter = 0
        
        for placeholder in unique_placeholders:
            p_lower = placeholder.lower()
            count = placeholder_counts[placeholder]
            
            # Handle repeated placeholders with arrays
            if count > 1 and ('section' in p_lower or 'agenda' in p_lower or 'item' in p_lower):
                # For repeated section/agenda placeholders, use bullets
                values = []
                for i in range(count):
                    if section_counter < len(bullets):
                        values.append(bullets[section_counter])
                        section_counter += 1
                    else:
                        values.append(f"Section {section_counter + 1}")
                        section_counter += 1
                mapping[placeholder] = values
            elif count > 1 and ('description' in p_lower or 'brief' in p_lower):
                # For repeated description placeholders, create short descriptions from bullets
                values = []
                for i in range(count):
                    if description_counter < len(bullets):
                        # Use a shortened version of the bullet or related content
                        bullet_text = bullets[description_counter]
                        # For descriptions, we can either use the full bullet or create a brief version
                        values.append(bullet_text[:80] if len(bullet_text) > 80 else bullet_text)
                        description_counter += 1
                    else:
                        values.append(f"Description {description_counter + 1}")
                        description_counter += 1
                mapping[placeholder] = values
            elif 'title' in p_lower or 'heading' in p_lower:
                mapping[placeholder] = title
            elif 'phase' in p_lower and ('name' in p_lower or 'icon' in p_lower):
                # Map phases to bullets
                if phase_counter < len(bullets):
                    mapping[placeholder] = bullets[phase_counter]
                    phase_counter += 1
                else:
                    mapping[placeholder] = f"Phase {phase_counter + 1}"
                    phase_counter += 1
            elif 'agenda item' in p_lower or 'item' in p_lower:
                # Map agenda items to bullets
                if item_counter < len(bullets):
                    mapping[placeholder] = bullets[item_counter]
                    item_counter += 1
                else:
                    mapping[placeholder] = f"Item {item_counter + 1}"
                    item_counter += 1
            elif 'description' in p_lower or 'detail' in p_lower or 'focus' in p_lower:
                # Map descriptions to content or bullets
                if description_counter < len(bullets):
                    mapping[placeholder] = bullets[description_counter]
                    description_counter += 1
                else:
                    mapping[placeholder] = content[:100] if content else f"Description {description_counter + 1}"
                    description_counter += 1
            elif 'client' in p_lower or 'company' in p_lower:
                mapping[placeholder] = additional_data.get('client_name', 'Client Name')
            elif 'date' in p_lower:
                mapping[placeholder] = additional_data.get('presentation_date', 'December 2025')
            elif 'page' in p_lower and 'number' in p_lower:
                mapping[placeholder] = str(slide_data.get('slide_number', ''))
            elif 'service' in p_lower and 'category' in p_lower:
                mapping[placeholder] = additional_data.get('service_category', 'Professional Services')
            elif 'tagline' in p_lower:
                mapping[placeholder] = additional_data.get('tagline', 'Excellence in Service')
            elif 'content' in p_lower or 'statement' in p_lower:
                mapping[placeholder] = content[:200] if content else "Professional services content"
            else:
                # Generic placeholder - try to use meaningful content
                if bullets:
                    # Cycle through bullets
                    mapping[placeholder] = bullets[len(mapping) % len(bullets)]
                else:
                    mapping[placeholder] = placeholder.replace('_', ' ').replace('[', '').replace(']', '').title()
        
        return mapping

    def _apply_fixed_placeholders(
        self,
        mapping: Dict[str, str],
        template_html: str,
        slide_data: Dict
    ) -> Dict[str, str]:
        """Ensure fixed placeholders like page numbers are always filled."""
        slide_number = slide_data.get("slide_number")
        if slide_number is not None:
            if "[PAGE NUMBER]" in template_html:
                mapping["PAGE NUMBER"] = str(slide_number)
            if "[SLIDE NUMBER]" in template_html:
                mapping["SLIDE NUMBER"] = str(slide_number)
        if "[APPROACH TITLE]" in template_html:
            mapping = self._apply_process_placeholders(mapping, slide_data)
        if "[ANALYSIS TITLE]" in template_html:
            mapping = self._apply_analysis_placeholders(mapping, slide_data)
        if "[CARD 1 TITLE]" in template_html:
            mapping = self._apply_card_placeholders(mapping, slide_data, template_html)
        return mapping

    def _apply_process_placeholders(self, mapping: Dict[str, str], slide_data: Dict) -> Dict[str, str]:
        title = slide_data.get("title", "Our approach")
        content = slide_data.get("content", "")
        intro = content.split("\n")[0].strip() if isinstance(content, str) else ""
        if not intro:
            intro = "Below we outline the approach and the sequence of phases used to deliver the engagement."

        bullets = slide_data.get("bullets", []) or []
        bullets = [b for b in bullets if isinstance(b, str) and b.strip()]

        phase_titles = []
        phase_details = [[] for _ in range(4)]

        for bullet in bullets:
            if ":" in bullet:
                left, right = bullet.split(":", 1)
                if len(left.split()) <= 4 and len(phase_titles) < 4:
                    phase_titles.append(left.strip())
                    if right.strip():
                        phase_details[len(phase_titles) - 1].append(right.strip())
                    continue
            if len(phase_titles) < 4:
                phase_titles.append(bullet.strip())
            else:
                phase_details[-1].append(bullet.strip())

        while len(phase_titles) < 4:
            phase_titles.append(f"Phase {len(phase_titles) + 1}")

        remaining = bullets[len(phase_titles):]
        if remaining:
            for idx, item in enumerate(remaining):
                phase_details[idx % 4].append(item)

        default_details = [
            "Confirm scope, stakeholders, and data sources.",
            "Assess current state and identify material gaps.",
            "Design the remediation plan and governance.",
            "Implement changes and validate outcomes.",
        ]

        for idx in range(4):
            if not phase_details[idx]:
                phase_details[idx] = [default_details[idx]]

        def to_list(items: List[str]) -> str:
            return "\n".join(f"<li>{item}</li>" for item in items[:4])

        mapping.setdefault("APPROACH TITLE", title)
        mapping.setdefault("INTRO PARAGRAPH", intro)

        labels = ["Phase 1", "Phase 2", "Phase 3", "Phase 4"]
        for idx in range(4):
            mapping.setdefault(f"PHASE {idx + 1} LABEL", labels[idx])
            mapping.setdefault(f"PHASE {idx + 1} TITLE", phase_titles[idx])
            mapping.setdefault(f"PHASE {idx + 1} BULLETS", to_list(phase_details[idx]))

        return mapping
    
    def _apply_card_placeholders(
        self,
        mapping: Dict[str, str],
        slide_data: Dict,
        template_html: str
    ) -> Dict[str, str]:
        title = slide_data.get("title", "Key highlights")
        content = slide_data.get("content", "") or ""
        bullets = slide_data.get("bullets", []) or []
        bullets = [b.strip() for b in bullets if isinstance(b, str) and b.strip()]

        sentences = []
        if isinstance(content, str) and content.strip():
            sentences = [s.strip() for s in re.split(r"(?<=[.!?])\\s+", content) if s.strip()]

        card_count = 3
        chunk_size = max(1, math.ceil(len(bullets) / card_count)) if bullets else 0

        def shorten(text: str, limit: int) -> str:
            if len(text) <= limit:
                return text
            return text[: limit - 3].rstrip() + "..."

        def to_list(items: List[str]) -> str:
            return "\n".join(f"<li>{item}</li>" for item in items[:4])

        def should_override(value: Optional[str]) -> bool:
            if value is None:
                return True
            cleaned = str(value).strip()
            if not cleaned:
                return True
            lowered = cleaned.lower()
            if lowered == title.lower():
                return True
            if lowered.startswith("card ") or lowered.startswith("focus area"):
                return True
            if lowered in {"title", "heading", "summary"}:
                return True
            return False

        for idx in range(card_count):
            if chunk_size:
                group = bullets[idx * chunk_size:(idx + 1) * chunk_size]
            else:
                group = []

            if not group and idx < len(sentences):
                group = [sentences[idx]]

            card_title = group[0] if group else f"Focus area {idx + 1}"
            card_text = sentences[idx] if idx < len(sentences) else (content.strip()[:160] if content else "")
            if not card_text:
                card_text = "Key priorities and recommendations for leadership consideration."

            bullet_items = group[1:] if len(group) > 1 else []
            if not bullet_items and group:
                bullet_items = [group[0]]
            if not bullet_items:
                bullet_items = ["Align stakeholders on scope and decisions."]

            title_key = f"CARD {idx + 1} TITLE"
            text_key = f"CARD {idx + 1} TEXT"
            bullets_key = f"CARD {idx + 1} BULLETS"

            if should_override(mapping.get(title_key)):
                mapping[title_key] = shorten(card_title, 48)
            if should_override(mapping.get(text_key)):
                mapping[text_key] = shorten(card_text, 180)
            if should_override(mapping.get(bullets_key)):
                mapping[bullets_key] = to_list(bullet_items)

        if should_override(mapping.get("TITLE HEADING")):
            mapping["TITLE HEADING"] = title
        if "[SUBTITLE TEXT]" in template_html:
            subtitle = sentences[0] if sentences else (content.strip()[:140] if content else "")
            if not subtitle:
                subtitle = "Summary of priorities, implications, and recommended actions."
            if should_override(mapping.get("SUBTITLE TEXT")):
                mapping["SUBTITLE TEXT"] = shorten(subtitle, 160)

        if "[KPI 1 VALUE]" in template_html:
            mapping = self._apply_kpi_placeholders(mapping, bullets, sentences)

        return mapping

    def _apply_kpi_placeholders(
        self,
        mapping: Dict[str, str],
        bullets: List[str],
        sentences: List[str]
    ) -> Dict[str, str]:
        kpi_values = []
        kpi_labels = []
        sources = bullets + sentences

        for text in sources:
            if len(kpi_values) >= 3:
                break
            percent_match = re.search(r"(\\d{1,3}\\s?%|\\d{1,3}\\s?percent)", text, re.IGNORECASE)
            currency_match = re.search(r"(\\$\\d+(?:\\.\\d+)?\\s?[MBK]?)", text)
            number_match = re.search(r"\\b(\\d{1,3})\\b", text)

            value = None
            if percent_match:
                value = percent_match.group(1).replace(" percent", "%").replace(" ", "")
            elif currency_match:
                value = currency_match.group(1).replace(" ", "")
            elif number_match:
                value = number_match.group(1)

            if value:
                cleaned = re.sub(r"\\$?\\d+(?:\\.\\d+)?\\s?[MBK%]?", "", text).strip(" -:;,.")
                label = cleaned or "Key metric"
                kpi_values.append(value)
                kpi_labels.append(label[:32])

        defaults = [("35%", "Coverage"), ("60%", "Efficiency"), ("90%", "Risk reduction")]
        for idx in range(3):
            if idx >= len(kpi_values):
                kpi_values.append(defaults[idx][0])
                kpi_labels.append(defaults[idx][1])

        for idx in range(3):
            mapping.setdefault(f"KPI {idx + 1} VALUE", kpi_values[idx])
            mapping.setdefault(f"KPI {idx + 1} LABEL", kpi_labels[idx])

        return mapping

    def _apply_analysis_placeholders(self, mapping: Dict[str, str], slide_data: Dict) -> Dict[str, str]:
        title = slide_data.get("title", "Impact analysis")
        content = slide_data.get("content", "")
        intro = content.split("\n")[0].strip() if isinstance(content, str) else ""
        if not intro:
            intro = "We assessed the impact and urgency across key dimensions to prioritize focus areas."

        bullets = slide_data.get("bullets", []) or []
        bullets = [b for b in bullets if isinstance(b, str) and b.strip()]

        quadrant_titles = [
            "High impact / High urgency",
            "High impact / Low urgency",
            "Low impact / High urgency",
            "Monitor",
        ]

        quadrant_bullets = [[] for _ in range(4)]
        for idx, bullet in enumerate(bullets):
            quadrant_bullets[idx % 4].append(bullet)

        def to_list(items: List[str]) -> str:
            return "\n".join(f"<li>{item}</li>" for item in items[:4]) or "<li>Key items identified</li>"

        mapping.setdefault("ANALYSIS TITLE", title)
        mapping.setdefault("ANALYSIS INTRO", intro)
        mapping.setdefault("X AXIS LABEL", "Urgency")
        mapping.setdefault("Y AXIS LABEL", "Impact")

        for idx in range(4):
            mapping.setdefault(f"QUADRANT {idx + 1} TITLE", quadrant_titles[idx])
            mapping.setdefault(f"QUADRANT {idx + 1} BULLETS", to_list(quadrant_bullets[idx]))

        insight_bullets = bullets[:4] if bullets else ["Prioritize high-impact, high-urgency actions."]
        mapping.setdefault("KEY INSIGHT BULLETS", to_list(insight_bullets))

        numeric_values = []
        for text in bullets:
            for match in re.findall(r"\\b(\\d{1,3})\\b", text):
                value = int(match)
                if 10 <= value <= 100:
                    numeric_values.append(value)
        while len(numeric_values) < 3:
            numeric_values.append(35 + 20 * len(numeric_values))

        chart_labels = [
            (bullets[0] if len(bullets) > 0 else "Signal A"),
            (bullets[1] if len(bullets) > 1 else "Signal B"),
            (bullets[2] if len(bullets) > 2 else "Signal C"),
        ]

        for idx in range(3):
            mapping.setdefault(f"CHART LABEL {idx + 1}", chart_labels[idx][:24])
            mapping.setdefault(f"CHART VALUE {idx + 1}", str(min(numeric_values[idx], 100)))

        return mapping
    

    
    def generate_presentation_html(self, slides: List[Dict], output_dir: Optional[str] = None, randomize_templates: bool = True) -> List[Dict]:
        """
        Generate HTML for all slides in a presentation using SW_HTML templates.
        
        Args:
            slides: List of slide data dicts
            output_dir: Optional directory to save filled HTML files
            randomize_templates: If True, use random template selection with variety
        
        Returns:
            List of dicts with html, html_path, template_used, etc.
        """
        results = []
        used_templates = set()  # Track used templates for variety
        previous_cache = self._request_llm_cache
        self._request_llm_cache = {}
        try:
            for idx, slide_data in enumerate(slides):
                # Mark first slide as cover
                if idx == 0 and 'is_cover' not in slide_data:
                    slide_data['is_cover'] = True
                
                # Mark last slide
                if idx == len(slides) - 1:
                    slide_data['is_last'] = True
                
                # Add slide number if not present
                if 'slide_number' not in slide_data:
                    slide_data['slide_number'] = idx + 1
                
                # Select template with optional randomization
                if randomize_templates:
                    template_num = self.catalog.get_random_template_for_content(slide_data, used_templates)
                else:
                    template_num = self.catalog.get_best_template_for_content(slide_data)
                
                used_templates.add(template_num)
                
                # Generate HTML for this slide
                result = self.generate_slide_html(slide_data, template_num=template_num, output_dir=output_dir)
                result['slide_number'] = slide_data['slide_number']
                results.append(result)
                
                logger.info(f"Generated slide {idx + 1}/{len(slides)} using template {template_num}")
        finally:
            self._request_llm_cache = previous_cache
        
        return results




