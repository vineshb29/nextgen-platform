"""
HTML Template Catalog
Maps the 16 HTML templates to slide types and capabilities based on analysis
"""

from typing import Dict, List, Optional
from enum import Enum


class SlideType(str, Enum):
    """Enum for slide types"""
    COVER = "cover"
    AGENDA = "agenda"
    CONTENT = "content"
    TABLE = "table"
    CHART = "chart"
    TWO_COLUMN = "two_column"
    SECTION_HEADER = "section_header"
    CONTACT = "contact"


class HTMLTemplateCatalog:
    """
    Catalog of 16 HTML templates with their characteristics
    Based on analysis of backend/SW_HTML/*.html files
    """
    
    def __init__(self):
        self.templates = {
            1: {
                "name": "Cover Slide",
                "type": SlideType.COVER,
                "description": "Main title slide with service category, tagline, and business domains",
                "placeholders": [
                    "[TITLE HERE]",
                    "[SERVICE CATEGORY]",
                    "[TAGLINE HERE]",
                    "[BUSINESS DOMAIN]",  # appears 3x
                    "[CLIENT NAME]",
                    "[PRESENTATION DATE]"
                ],
                "features": ["animated_shapes", "icon_decorations"],
                "best_for": "presentation_opening"
            },
            2: {
                "name": "Agenda Slide",
                "type": SlideType.AGENDA,
                "description": "5-item agenda with icons and descriptions",
                "placeholders": [
                    "[TITLE HERE]",
                    "[SECTION HEADING]",  # appears 5x
                    "[BRIEF DESCRIPTION OF CONTENT]",  # appears 5x
                    "[COMPANY NAME]",
                    "[PRESENTATION DATE]"
                ],
                "features": ["icons", "hover_effects", "circular_graphic"],
                "best_for": "table_of_contents"
            },
            3: {
                "name": "Strategic Highlights",
                "type": SlideType.CONTENT,
                "description": "Three-card layout with summary text and bullet highlights",
                "placeholders": [
                    "[TITLE HEADING]",
                    "[SUBTITLE TEXT]",
                    "[CARD 1 TITLE]",
                    "[CARD 1 TEXT]",
                    "[CARD 1 BULLETS]",
                    "[CARD 2 TITLE]",
                    "[CARD 2 TEXT]",
                    "[CARD 2 BULLETS]",
                    "[CARD 3 TITLE]",
                    "[CARD 3 TEXT]",
                    "[CARD 3 BULLETS]",
                    "[PAGE NUMBER]",
                    "[CLIENT NAME]",
                    "[PRESENTATION DATE]"
                ],
                "features": ["highlight_cards", "icon_blocks"],
                "best_for": "strategic_overview"
            },
            4: {
                "name": "Key Focus Areas",
                "type": SlideType.CONTENT,
                "description": "Three focus cards with KPI strip for quantified outcomes",
                "placeholders": [
                    "[TITLE HEADING]",
                    "[SUBTITLE TEXT]",
                    "[CARD 1 TITLE]",
                    "[CARD 1 TEXT]",
                    "[CARD 1 BULLETS]",
                    "[CARD 2 TITLE]",
                    "[CARD 2 TEXT]",
                    "[CARD 2 BULLETS]",
                    "[CARD 3 TITLE]",
                    "[CARD 3 TEXT]",
                    "[CARD 3 BULLETS]",
                    "[KPI 1 VALUE]",
                    "[KPI 1 LABEL]",
                    "[KPI 2 VALUE]",
                    "[KPI 2 LABEL]",
                    "[KPI 3 VALUE]",
                    "[KPI 3 LABEL]",
                    "[PAGE NUMBER]",
                    "[CLIENT NAME]",
                    "[PRESENTATION DATE]"
                ],
                "features": ["focus_cards", "kpi_strip"],
                "best_for": "key_messages"
            },
            5: {
                "name": "Global Presence",
                "type": SlideType.CONTENT,
                "description": "Geographic reach and international capabilities",
                "placeholders": [
                    "[GEOGRAPHIC REACH HEADING]",
                    "[INTERNATIONAL PRESENCE HEADLINE]",
                    "[COMPANY INTERNATIONAL PRESENCE]",
                    "[PARTICULAR VALUE YOU PROVIDE ACROSS INTERNATIONAL BORDERS]",
                    "[NUMBER VALUE]",  # appears 3x
                    "[STAT PLACEHOLDER]",  # appears 3x
                    "[GLOBAL SUPPORT HEADING]",
                    "[COLLABORATIVE APPROACH HEADLINE]",
                    "[COMPANY NAME]",
                    "[CLIENT NAME]"
                ],
                "features": ["world_map_graphic", "stat_circles"],
                "best_for": "global_capabilities"
            },
            6: {
                "name": "Service Categories",
                "type": SlideType.TABLE,
                "description": "6-item service grid with descriptions",
                "placeholders": [
                    "[SERVICE CATEGORY HEADING]",
                    "[SERVICE CATEGORY IN CLIENT NAME]",
                    "[SERVICE CATEGORY TITLE]",  # appears 6x
                    "[SERVICE NAME]",  # appears 6x
                    "[SERVICE DESCRIPTION - EMPHASIS]",  # appears 6x
                    "[CLIENT NAME]"
                ],
                "features": ["service_grid", "icons"],
                "best_for": "service_overview"
            },
            7: {
                "name": "Service Focus Areas",
                "type": SlideType.TABLE,
                "description": "Detailed service breakdown with visual elements",
                "placeholders": [
                    "[SERVICE CATEGORY HEADING]",
                    "[SERVICE CATEGORY TITLE]",  # appears multiple times
                    "[SERVICE NAME DESCRIPTIVE]",  # appears multiple times
                    "[SERVICE VALUE ADDITION - FOCUS]",  # appears multiple times
                    "[CLIENT NAME]"
                ],
                "features": ["icons", "circular_layouts"],
                "best_for": "detailed_services"
            },
            8: {
                "name": "Service Capabilities",
                "type": SlideType.TABLE,
                "description": "Comprehensive service listing with categories",
                "placeholders": [
                    "[SECTION TITLE]",
                    "[ENTERPRISE DESCRIPTIVE STATEMENT ABOUT FLAVOR PROVIDING]",
                    "[SERVICE CATEGORY]",  # appears multiple times
                    "[SERVICE NAME]",  # appears multiple times
                    "[KEY SERVICE UNDER THIS CATEGORY]",  # appears multiple times
                    "[ADDITIONAL SERVICE HEADING]",
                    "[CLIENT NAME ABREVIATED]",
                    "[CLIENT NAME]"
                ],
                "features": ["category_cards", "bullet_lists", "icons"],
                "best_for": "capability_matrix"
            },
            9: {
                "name": "Methodology/Process",
                "type": SlideType.CHART,
                "description": "Four-phase approach with explanatory bullets",
                "placeholders": [
                    "[APPROACH TITLE]",
                    "[INTRO PARAGRAPH]",
                    "[PHASE 1 LABEL]",
                    "[PHASE 1 TITLE]",
                    "[PHASE 1 BULLETS]",
                    "[PHASE 2 LABEL]",
                    "[PHASE 2 TITLE]",
                    "[PHASE 2 BULLETS]",
                    "[PHASE 3 LABEL]",
                    "[PHASE 3 TITLE]",
                    "[PHASE 3 BULLETS]",
                    "[PHASE 4 LABEL]",
                    "[PHASE 4 TITLE]",
                    "[PHASE 4 BULLETS]",
                    "[CLIENT NAME]",
                    "[PRESENTATION DATE]"
                ],
                "features": ["process_flow", "phase_cards", "bulleted_steps"],
                "best_for": "process_methodology"
            },
            10: {
                "name": "Case Study",
                "type": SlideType.CHART,
                "description": "Success story with challenge, approach, and results",
                "placeholders": [
                    "[CASE STUDY HEADING]",
                    "[PROJECT NAME OR CLIENT COUNTRY]",
                    "[ENGAGEMENT FOCUS AREA]",
                    "[INDUSTRY REQUIREMENT]",
                    "[ENGAGEMENT CHAPTER STORY REGARDING THEY HALPED CLIENT]",
                    "[GLOBAL CONSULTANT APPROACH]",
                    "[HOWNESSY PLANNING RAN CONSULTANT CLIENT]",
                    "[HOW CONSULTANT PULLED INTERNATIONAL RAN CLIENT]",
                    "[MEASURABLE IMPACT CATEGORY]",  # appears 3x
                    "[QUANTIFIABLE OUTCOME]",  # appears 3x
                    "[CLEAR DEFINITION OF SUCCESS VALUE OUTCOMES]",
                    "[CLIENT NAME]"
                ],
                "features": ["impact_metrics", "before_after"],
                "best_for": "case_study"
            },
            11: {
                "name": "Analysis Matrix",
                "type": SlideType.TABLE,
                "description": "2x2 analysis matrix with insights and signal strength",
                "placeholders": [
                    "[ANALYSIS TITLE]",
                    "[ANALYSIS INTRO]",
                    "[X AXIS LABEL]",
                    "[Y AXIS LABEL]",
                    "[QUADRANT 1 TITLE]",
                    "[QUADRANT 1 BULLETS]",
                    "[QUADRANT 2 TITLE]",
                    "[QUADRANT 2 BULLETS]",
                    "[QUADRANT 3 TITLE]",
                    "[QUADRANT 3 BULLETS]",
                    "[QUADRANT 4 TITLE]",
                    "[QUADRANT 4 BULLETS]",
                    "[KEY INSIGHT BULLETS]",
                    "[CHART LABEL 1]",
                    "[CHART VALUE 1]",
                    "[CHART LABEL 2]",
                    "[CHART VALUE 2]",
                    "[CHART LABEL 3]",
                    "[CHART VALUE 3]",
                    "[CLIENT NAME]",
                    "[PRESENTATION DATE]"
                ],
                "features": ["matrix", "insight_cards", "mini_chart"],
                "best_for": "analysis_summary"
            },
            12: {
                "name": "Team & People",
                "type": SlideType.AGENDA,
                "description": "People-focused slide with team values",
                "placeholders": [
                    "[SECTION HEADING]",
                    "[TEAM VALUE PROPOSITION]",
                    "[PEOPLE-DRIVEN APPROACH MEANS]",
                    "[ENTERPRISE EMPHASIS ON DIVERSE TEAM]",
                    "[EMPHASIS QUALITY & COACHING ATTRIBUTED BY ENVIRONMENT]",
                    "[CLIENT HOSPITAL FOSTERED TOGETHER CATALYST]",
                    "[DISTINCTLY PLACEHOLDER SPACE VALUER'S LEADERSHIP]",
                    "[PURPOSIVE METHOD OS-HVOIDED]",
                    "[CLIENT NAME ABREVIATED]",
                    "[CLIENT NAME]",
                    "[PRESENTATION DATE]"
                ],
                "features": ["people_icons", "value_statements"],
                "best_for": "team_culture"
            },
            13: {
                "name": "Engagement Approach",
                "type": SlideType.TABLE,
                "description": "Detailed engagement methodology and differentiators",
                "placeholders": [
                    "[HAND-TO-HAND CASE APOACH]",
                    "[ENGAGEMENT DIFFERENTIATORS]",
                    "[HIGH DIFFERENTIATOR PLACEHOLDER KNOWLEDGE WITH LOCAL MARKET PROFICIENCY WITH CARRIER UBIQUIT TECHNICAL KNOWN]",
                    "[GLOBAL PRESENCE CLUSTER]",
                    "[ENTERPRISE LEADING REGIONAL BRANCH NEW ENTOURGES SPECIFIC BOT TO ROWNER thermometer]",
                    "[COMPREHENSIVEATER FRAMEWORK APPLIED WITH RELEVANCE HAND-TO-GIVE APPROACH EMANYжи]",
                    "[CUSTOMER VALUE PENSION STATEMENT OF DESIRED OUTCOME]",
                    "[EXECUTIVE NAME OR CURRENT OR LVL X GROUP]",
                    "[CLIENT NAME ABREVIATED]",
                    "[CLIENT NAME]"
                ],
                "features": ["differentiator_cards", "framework_visual"],
                "best_for": "engagement_strategy"
            },
            14: {
                "name": "Process Steps",
                "type": SlideType.AGENDA,
                "description": "Multi-step engagement process with phases",
                "placeholders": [
                    "[ENGAGEMENT PROCESS NAME]",
                    "[APPROACH STRATEGY]",
                    "[EVALUATION PHASE]",  # appears 4x
                    "[PHASE DESCRIPTION]",  # appears 4x
                    "[ASSESSMENT EXPLICIT FRONTIER INSIGHT]",
                    "[CONTINUOUS SPLIT PRACTICAL ADVICE]",
                    "[EMPIRICAL EXPERTISE OFFERING ACCESS]",
                    "[ENGAGEMENT ADVISORY CAPABILITIES]",
                    "[CLIENT NAME ABREVIATED]",
                    "[CLIENT NAME]",
                    "[DATE AND TIME]"
                ],
                "features": ["step_by_step_process", "phase_boxes"],
                "best_for": "process_workflow"
            },
            15: {
                "name": "Contact Information",
                "type": SlideType.CONTACT,
                "description": "Contact details with location and team info",
                "placeholders": [
                    "[CONTACT INFO HEADING]",
                    "[CONTACT INFO HEAD]",
                    "[PRIMARY CONTACT NAME]",
                    "[ROLE AND TITLE]",
                    "[TEAM LEADER NAME]",
                    "[EMAIL ADDRESS]",
                    "[CONTACT NUMBER]",
                    "[CITY COUNTRBY LOCATION]",
                    "[LINKEDIN PROFILE]",
                    "[COMPANY WEBSITE]",
                    "[CONNECTION YOUBSITE]",
                    "[DATE CONTACT DATE]",
                    "[CLIENT NAME DEPARTMENT]",
                    "[CLIENT NAME ABREVIATED]",
                    "[CLIENT NAME]"
                ],
                "features": ["contact_cards", "location_info", "social_links"],
                "best_for": "closing_contact"
            },
            16: {
                "name": "Thank You / Follow Up",
                "type": SlideType.CONTACT,
                "description": "Closing slide with next steps and contact",
                "placeholders": [
                    "[CARRIER SERVICE CARRIER]",
                    "[COLLABORATION SUMMARY ECHO]",
                    "[CONTACT AVAILABLE MATRIX]",
                    "[CONTACT CONNECTION]",
                    "[CONTACT MANAGEMENT ADDRESS]",
                    "[ PHONE SUPPORT ACCESS]",
                    "[CRAWLTUDIO DITE website]",
                    "[DATE CONNECT]",
                    "[CLIENT NAME DIRECTIONS]",
                    "[CLIENT NAME NASCISION]",
                    "[CLIENT NAME]"
                ],
                "features": ["thank_you_message", "next_steps", "contact_matrix"],
                "best_for": "presentation_closing"
            }
        }
    
    def get_template(self, template_num: int) -> Optional[Dict]:
        """Get template information by number"""
        return self.templates.get(template_num)
    
    def get_template_for_slide_type(self, slide_type: str) -> List[int]:
        """Get list of template numbers that match a given slide type"""
        matching = []
        for num, template in self.templates.items():
            if template["type"] == slide_type:
                matching.append(num)
        return matching
    
    def get_best_template_for_content(self, slide_data: Dict) -> int:
        """
        Select best template based on slide content characteristics
        Returns template number (1-16)
        """
        # Cover slide
        if slide_data.get("is_cover") or slide_data.get("type") == "cover":
            return 1
        
        # Contact/closing slides
        if "contact" in str(slide_data.get("title", "")).lower():
            return 15
        if "thank" in str(slide_data.get("title", "")).lower() or slide_data.get("is_last"):
            return 16
        
        # Agenda/table of contents
        if "agenda" in str(slide_data.get("title", "")).lower() or slide_data.get("type") == "agenda":
            return 2
        
        # Process/methodology
        if any(word in str(slide_data.get("title", "")).lower() for word in ["process", "methodology", "approach"]):
            return 9
        
        # Case study
        if any(word in str(slide_data.get("title", "")).lower() for word in ["case study", "success story"]):
            return 10
        
        if any(word in str(slide_data.get("title", "")).lower() for word in ["analysis", "assessment", "impact", "matrix"]):
            return 11
        
        # Service-related
        if "service" in str(slide_data.get("title", "")).lower():
            return 4
        
        # Values/culture
        if any(word in str(slide_data.get("title", "")).lower() for word in ["value", "mission", "culture"]):
            return 4
        
        # Table or data-heavy
        if slide_data.get("has_table") or len(slide_data.get("bullets", [])) > 6:
            return 4
        
        # Default to content slide
        return 3
    
    def get_all_templates(self) -> Dict[int, Dict]:
        """Get all templates"""
        return self.templates
    
    def get_random_template_for_content(self, slide_data: Dict, used_templates: set = None) -> int:
        """
        Select random template with variety - avoids repeating same template.
        Falls back to best template if all similar templates used.
        
        Args:
            slide_data: Dict with slide content
            used_templates: Set of already used template numbers in this deck
        
        Returns:
            Template number (1-16)
        """
        import random
        
        if used_templates is None:
            used_templates = set()
        
        # DEBUG: Log input
        title = str(slide_data.get("title", "")).lower()
        slide_type = slide_data.get("type", "")
        print(f"\n[TEMPLATE SELECTOR] ===================================")
        print(f"  Input title: '{slide_data.get('title', 'N/A')}'")
        print(f"  Slide type: '{slide_type}'")
        print(f"  Is cover: {slide_data.get('is_cover', False)}")
        print(f"  Is last: {slide_data.get('is_last', False)}")
        print(f"  Used templates so far: {used_templates}")
        
        # Fixed templates (don't randomize these)
        if slide_data.get("is_cover") or slide_type == "cover":
            print(f"  ➜ FIXED: Cover slide → Template 1")
            return 1
        if "contact" in title:
            print(f"  ➜ FIXED: Contact slide → Template 15")
            return 15
        if "thank" in title or slide_data.get("is_last"):
            print(f"  ➜ FIXED: Closing slide → Template 16")
            return 16
        if "agenda" in title or slide_type == "agenda":
            print(f"  ➜ FIXED: Agenda slide → Template 2")
            return 2
        
        # Variable templates (randomize within pool)
        candidates = []
        selection_reason = "default"
        
        if any(word in title for word in ["process", "methodology", "approach"]):
            candidates = [9]
            selection_reason = "process/methodology"
        elif any(word in title for word in ["case study", "success"]):
            candidates = [10]
            selection_reason = "case study"
        elif any(word in title for word in ["analysis", "assessment", "impact", "matrix"]):
            candidates = [11]
            selection_reason = "analysis"
        elif "service" in title:
            candidates = [4]
            selection_reason = "services"
        elif any(word in title for word in ["value", "mission", "culture"]):
            candidates = [4]
            selection_reason = "values/culture"
        elif any(word in title for word in ["team", "people"]):
            candidates = [4]
            selection_reason = "team/people"
        elif any(word in title for word in ["global", "international", "presence"]):
            candidates = [3]
            selection_reason = "global presence"
        elif slide_data.get("has_table") or len(slide_data.get("bullets", [])) > 6:
            candidates = [4]
            selection_reason = "data-heavy"
        else:
            candidates = [3, 4]
            selection_reason = "general content"
        
        print(f"  Selection reason: {selection_reason}")
        print(f"  Candidate templates: {candidates}")
        
        # Filter out used templates if possible
        available = [t for t in candidates if t not in used_templates]
        if not available:
            print(f"  ⚠ All candidates used, resetting pool")
            available = candidates
        
        selected = random.choice(available)
        print(f"  Available after filtering: {available}")
        print(f"  ✓ SELECTED: Template {selected}")
        print(f"[TEMPLATE SELECTOR] ===================================\n")
        
        return selected

