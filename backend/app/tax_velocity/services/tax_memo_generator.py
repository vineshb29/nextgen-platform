"""
Tax Memo Generation Service
Handles generation of comprehensive tax memoranda from conversation context.
"""

from __future__ import annotations

import json
import logging
import asyncio
import inspect
from datetime import datetime
from pathlib import Path
from typing import Optional, Dict, Any, List
from jinja2 import Template
from tenacity import RetryError

from app.core.llm_client import chat, chat_for_purpose
from app.schemas.tax_memo import (
    TaxMemoRequest,
    TaxMemoResponse,
    TaxMemoData,
)
from app.tax_velocity.services.docx_generator import get_docx_skill_requirements

logger = logging.getLogger(__name__)


def _docx_skill_prompt_block() -> str:
    requirements = "\n".join(f"- {item}" for item in get_docx_skill_requirements())
    return f"""{requirements}
- Draft the memo so the downstream Word renderer can create a professional, visually reviewable DOCX: use clear heading levels, compact paragraphs, deliberate tables, source tables, limitations, and review markers.
- Do not include implementation notes, renderer commands, or tool/process commentary inside the memo body."""

# -------------------------------------------------------------------------
# Template Loading
# -------------------------------------------------------------------------
PROMPTS_DIR = Path(__file__).resolve().parent.parent / "prompts"

try:
    TAX_MEMO_TEMPLATE = (PROMPTS_DIR / "tax_memo_template.jinja2").read_text(encoding="utf-8")
    TAX_MEMO_GENERATION_PROMPT = (PROMPTS_DIR / "tax_memo_generation.jinja2").read_text(encoding="utf-8")
except FileNotFoundError:
    logger.warning("⚠️ Tax Memo Jinja2 templates not found. Using fallback defaults.")
    TAX_MEMO_TEMPLATE = "{{ content }}"
    TAX_MEMO_GENERATION_PROMPT = "You are a tax expert. Generate a memo for {{ CLIENT_NAME }}."


# -------------------------------------------------------------------------
# Main Generation Functions
# -------------------------------------------------------------------------

def generate_tax_memo(
    request: TaxMemoRequest,
    chat_history: List[Dict[str, Any]],
    context_json: str = "",
    attachments_text: str = "",
) -> TaxMemoResponse:
    """
    Generate a comprehensive tax memorandum based on conversation history.
    Returns structured data (TaxMemoData) and rendered Markdown content.
    """
    try:
        # 1. Parse KB context
        context = {}
        if context_json:
            try:
                context = json.loads(context_json)
            except json.JSONDecodeError:
                context = {}

        # 2. Build Prompts
        system_prompt = _build_system_prompt(request)
        user_prompt = _build_user_prompt(
            request=request,
            chat_history=chat_history,
            context=context,
            attachments_text=attachments_text,
        )

        # 3. Call LLM
        response = chat(
            system=system_prompt,
            user=user_prompt,
            temperature=0.1,
            max_tokens=20000,
        )

        # 4. Parse Response (JSON vs Markdown)
        try:
            # Clean up potential markdown code blocks
            cleaned_response = response
            if "```json" in response:
                cleaned_response = response.split("```json")[1].split("```")[0].strip()
            elif "```" in response:
                cleaned_response = response.split("```")[1].strip()

            memo_data_dict = json.loads(cleaned_response)
            memo_data = TaxMemoData(**memo_data_dict)
            
            # Render final markdown from data
            memo_content = _render_memo_template(memo_data)

            return TaxMemoResponse(
                success=True,
                memo_content=memo_content,
                memo_data=memo_data,
            )

        except (json.JSONDecodeError, ValueError) as e:
            # Fallback if LLM returns raw text
            logger.warning(f"LLM output parsing failed ({str(e)}). Returning raw text.")
            return TaxMemoResponse(
                success=True,
                memo_content=response,
                memo_data=None,
                warnings=["Generated content could not be structured strictly. Formatting may vary."]
            )

    except Exception as e:
        logger.error(f"Tax Memo Generation Error: {e}", exc_info=True)
        return TaxMemoResponse(
            success=False,
            error_message=f"Failed to generate tax memo: {str(e)}"
        )


async def generate_tax_memo_from_conversation(
    client_name: str,
    subject_line: str,
    chat_history: List[Dict[str, Any]],
    context_json: str = "",
    attachments_text: str = "",
    memo_prompt: str = "",
    focus_jurisdictions: Optional[List[str]] = None,
    focus_tax_types: Optional[List[str]] = None,
    skip_kb_enrichment: bool = False,
    force_regulatory_index: bool = True,
) -> str:
    """
    Generate a tax memo directly as Markdown (non-structured).
    Compatible with Word document generator.
    Now async to work with FastAPI's event loop.
    """
    try:
        # 1. Prepare Context
        existing_context = {}
        if context_json:
            try:
                existing_context = json.loads(context_json)
            except json.JSONDecodeError:
                pass

        # 2. KB Enrichment (Optional)
        if not skip_kb_enrichment:
            try:
                maybe_context = enrich_context_with_kb_search(
                    chat_history=chat_history,
                    focus_jurisdictions=focus_jurisdictions,
                    focus_tax_types=focus_tax_types,
                    existing_context=existing_context,
                    search_index="your-search-index" if force_regulatory_index else None,
                    seed_query=f"{subject_line}. {memo_prompt}".strip(),
                )
                context = await maybe_context if inspect.isawaitable(maybe_context) else maybe_context
            except RetryError as retry_err:
                logger.error(f"KB enrichment failed after retries (likely Azure OpenAI connection issue). Continuing without enrichment. Error: {retry_err}")
                context = existing_context
            except asyncio.TimeoutError:
                logger.warning("KB enrichment timed out; using existing context.")
                context = existing_context
            except Exception as enrich_error:
                logger.warning(f"KB enrichment failed; using existing context. Error: {enrich_error}")
                context = existing_context
        else:
            context = existing_context

        # 3. Prompt Construction
        current_date = datetime.now().strftime("%Y-%m-%d")
        
        # Safe template rendering
        try:
            template = Template(TAX_MEMO_GENERATION_PROMPT)
            system_prompt = template.render(
                CURRENT_DATE=current_date,
                TAX_YEAR=datetime.now().year,
                JURISDICTIONS=", ".join(focus_jurisdictions) if focus_jurisdictions else "Netherlands",
                CLIENT_NAME=client_name,
            )
        except Exception:
            system_prompt = f"You are a tax expert. Date: {current_date}. Client: {client_name}."

        kb_context_section = ""
        if context.get("search_results"):
            kb_context_section = f"\n**KNOWLEDGE BASE CONTEXT:**\n{context.get('search_results', '')}\n"

        user_prompt = f"""Generate a comprehensive tax memorandum based on our conversation.

**CLIENT:** {client_name}
**SUBJECT:** {subject_line}
{f'**FOCUS:** {", ".join(focus_jurisdictions)}' if focus_jurisdictions else ''}
{f'**CUSTOM MEMO PROMPT:** {memo_prompt}' if memo_prompt else ''}

**CONVERSATION:**
{_format_chat_history(chat_history[-15:]) or '(No chat context provided)'}

{kb_context_section}

{f'**ATTACHMENTS:**\n{attachments_text}' if attachments_text else ''}

**INSTRUCTIONS:**
- Write in professional British English.
- Use valid Markdown formatting.
- Include a standard header block (**To**, **From**, **Date**, **Subject**).
- Structure: Executive Summary, Facts, Issues, Law, Analysis, Conclusion.
- Use bullet points ONLY for lists of distinct items (max 3-4 bullets per section).
- Use numbered lists ONLY when steps or sequences are important.
- Write most content as proper paragraphs, NOT bullet points.
- Avoid excessive formatting with bullets or numbers on nearly every sentence.
- Do NOT include 'Here is the memo'.
- Include a controlled "Limitations, Reliance and Intended Use" section for review. Treat it as template-driven professional wording, not a generic AI disclaimer.
- Add a "Quality Gate" section that identifies jurisdiction, tax period, tax area, facts, assumptions, missing facts, source support, citation gaps, uncertainty, audience suitability, and senior review requirements.
- Prioritize legal and regulatory citations from the your-search-index index context where available.
- Keep content structured for downstream python-docx rendering (MEMORANDUM DETAILS, scope note, executive summary, analytical sections, sources with URLs). Never use "Metadata" or "meta data" as a section title or heading; instead, use "MEMORANDUM DETAILS" or "ENGAGEMENT PROFILE" for any document profile fields (Client, Jurisdictional focus, Tax year considered, Primary taxes implicated, and Scope note).

**DOCX CREATION SKILL CONTRACT:**
{_docx_skill_prompt_block()}
"""

        # 4. LLM Call
        response = chat(
            system=system_prompt,
            user=user_prompt,
            temperature=0.1,
            max_tokens=20000,
        )
        return response
        
    except RetryError as retry_err:
        logger.error(f"LLM call failed after retries. Check Azure OpenAI configuration. Error: {retry_err}", exc_info=True)
        error_detail = str(retry_err.last_attempt.exception() if retry_err.last_attempt else retry_err)
        return f"Error: Unable to connect to Azure OpenAI service. Please check your configuration (endpoint, deployment name, API key). Details: {error_detail}"
    except Exception as e:
        logger.error(f"Markdown Memo Generation failed: {e}", exc_info=True)
        return f"Error generating tax memo: {str(e)}"


# -------------------------------------------------------------------------
# Metadata & Validation (Required for API/UI)
# -------------------------------------------------------------------------

def extract_memo_metadata(chat_history: List[Dict[str, Any]]) -> Dict[str, Any]:
    """
    Analyzes chat history to extract potential memo metadata (Client, Subject, Entity).
    Used to pre-fill the UI form before generation.
    """
    try:
        # Use last 15 messages for context
        conversation_text = _format_chat_history(chat_history[-15:])
        
        prompt = f"""Analyze this conversation and extract metadata for a Tax Memo.
        Return a valid JSON object with:
        - client_name (string, infer from context/greetings if not explicit)
        - client_entity (string, specific legal entity e.g. 'BV' if mentioned)
        - subject_line (string, concise summary of the tax issue)
        - focus_jurisdictions (list of strings, e.g. ["Netherlands"])
        - focus_tax_types (list of strings)

        If information is missing, use empty strings or lists.

        Conversation:
        {conversation_text}
        """

        response = chat(
            system="You are a data extraction assistant. Return JSON only.",
            user=prompt,
            temperature=0.1,
            max_tokens=20000
        )
        
        # Clean up JSON
        if "```json" in response:
            response = response.split("```json")[1].split("```")[0].strip()
        elif "```" in response:
            response = response.split("```")[1].strip()

        return json.loads(response)

    except Exception as e:
        logger.error(f"Metadata extraction failed: {e}")
        # Return safe defaults
        return {
            "client_name": "",
            "client_entity": "",
            "subject_line": "",
            "focus_jurisdictions": [],
            "focus_tax_types": []
        }


def validate_memo_completeness(memo_data: TaxMemoData) -> List[str]:
    """
    Validate that the memo has all critical sections populated.
    """
    warnings = []
    if not memo_data.executive_summary or len(memo_data.executive_summary) < 20:
        warnings.append("Executive summary is missing or too short")
    if not memo_data.key_conclusion:
        warnings.append("Key conclusion is missing")
    if not memo_data.tax_issues:
        warnings.append("No tax issues identified")
    return warnings


# -------------------------------------------------------------------------
# Context Enrichment Helpers
# -------------------------------------------------------------------------

def extract_tax_topics_from_conversation(
    chat_history: List[Dict[str, Any]],
    focus_jurisdictions: Optional[List[str]] = None,
    focus_tax_types: Optional[List[str]] = None,
) -> List[str]:
    """
    Extract key tax topics from conversation for KB searching.
    """
    try:
        recent_history = chat_history[-10:]
        conversation_text = _format_chat_history(recent_history)
        
        prompt = f"""Extract 3-5 specific tax search queries from this conversation.
        Focus: {focus_jurisdictions or 'General'}, {focus_tax_types or 'General'}.
        Return ONLY a JSON list of strings (e.g. ["Dutch dividend withholding tax", "Article 10a VPB"])."""
        
        response = chat(
            system="Return JSON array only.",
            user=f"{prompt}\n\n{conversation_text}",
            temperature=0.1,
            max_tokens=20000
        )
        
        topics = json.loads(response)
        if isinstance(topics, list):
            return topics[:5]
        return []
    except Exception as e:
        logger.warning(f"Topic extraction failed: {e}")
        # Fallback
        if focus_jurisdictions:
            return [f"{j} tax regulations" for j in focus_jurisdictions[:3]]
        return []


def enrich_context_with_kb_search(
    chat_history: List[Dict[str, Any]],
    focus_jurisdictions: Optional[List[str]] = None,
    focus_tax_types: Optional[List[str]] = None,
    existing_context: Optional[Dict[str, Any]] = None,
    search_index: Optional[str] = None,
    seed_query: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Perform targeted knowledge base searches to enrich memo context.
    Separates prior case tax memos search (from Knowledge Hub) and regulatory law indices search,
    scoring and filtering prior memos, and gracefully ignoring missing regulatory indices.
    """
    from app.tax_velocity.services.rag_core import retrieve_context
    
    logger.info("🔍 Enriching memo context with separate prior case and regulatory searches...")
    
    jurisdictions = focus_jurisdictions or ["Netherlands"]
    tax_types = focus_tax_types or ["Corporate Income Tax"]
    
    # 1. Build Case Signature (Phase 2)
    subject_line = seed_query or "Tax Memorandum Analysis"
    memo_prompt = "Analyze the tax matters in the conversation and draft a comprehensive memo."
    attachments_text = ""
    if existing_context and existing_context.get("search_results"):
        attachments_text = existing_context.get("search_results", "")
        
    case_signature = build_tax_case_signature(
        subject_line=subject_line,
        memo_prompt=memo_prompt,
        chat_history=chat_history,
        attachments_text=attachments_text,
        focus_jurisdictions=jurisdictions,
        focus_tax_types=tax_types,
    )
    
    semantic_query = case_signature.get("semantic_search_query") or subject_line
    logger.info(f"Generated case signature semantic query: '{semantic_query}'")
    
    all_kb_texts = []
    all_citations = []
    
    # Check existing context first
    if existing_context:
        if existing_context.get("search_results"):
            all_kb_texts.append(f"### Previous Context\n{existing_context['search_results']}")
        if existing_context.get("citations"):
            all_citations.extend(existing_context["citations"])

    # 2. Search Knowledge Hub for similar prior-case memos (Phase 2 & 3)
    try:
        logger.info("Searching Knowledge Hub for relevant prior tax memos...")
        # Appending '(uploaded document)' ensures _has_knowledge_hub_intent triggers inside search_agent,
        # which queries only the local/Knowledge Hub index when domains=[] is passed.
        prior_memos_res = retrieve_context(
            user_query=f"{semantic_query} (uploaded document)",
            domain="Tax",
            domains=[],  # Keep empty so that it searches only the Knowledge Hub and skips broad search
            top_k=5,
            priority="local-first",
        )
        
        # Parse and score each candidate prior memo for relevance
        raw_hits = prior_memos_res.get("raw_hits") or []
        relevant_memos_count = 0
        
        for hit in raw_hits:
            content_text = hit.get("_content") or hit.get("content") or hit.get("snippet") or ""
            if not content_text or len(content_text.strip()) < 100:
                continue
                
            metadata = {
                "title": hit.get("original_filename") or hit.get("filename") or hit.get("title") or "Prior Memo",
                "source": hit.get("_source") or "Knowledge Hub",
                "id": hit.get("document_id") or hit.get("id") or "unknown",
            }
            
            # Score this prior memo's relevance
            relevance = score_prior_memo_relevance(
                case_signature=case_signature,
                prior_memo_content=content_text,
                prior_memo_metadata=metadata,
            )
            
            score = relevance.get("relevance_score", 0.0)
            logger.info(f"Prior memo '{metadata['title']}' scored relevance: {score:.2f}")
            
            # Only use if relevance score is >= 0.70 (Phase 3 requirements)
            if score >= 0.70:
                relevant_memos_count += 1
                reason = relevance.get("reason", "")
                usage = relevance.get("recommended_usage", "")
                copy_protection = relevance.get("copy_protection_facts", [])
                
                # Format a packaged prior-memo block
                prior_memo_block = (
                    f"### PRIOR MEMO REFERENCE: {metadata['title']}\n"
                    f"**Relevance Score:** {score:.2f}\n"
                    f"**Analysis of Prior Case Relevance:** {reason}\n"
                    f"**How to Use Prior Case Reasoning:** {usage}\n"
                    f"**STRICT COPY PROTECTION RULES - NEVER COPY THESE FACTS:**\n"
                    + "\n".join([f"- {fact}" for fact in copy_protection]) + "\n\n"
                    f"**Prior Case Content and Analysis Framework:**\n"
                    f"{content_text[:8000]}\n"
                )
                all_kb_texts.append(prior_memo_block)
                
                # Annotate citation as knowledge_hub
                citation = {
                    "title": metadata["title"],
                    "source": metadata["source"],
                    "index": "knowledge_hub",
                    "snippet": f"Prior tax case with relevance score of {score:.2f}.",
                    "source_type": "knowledge_hub",
                    "sourceType": "knowledge_hub",
                    "relevance_score": score,
                    "verified": True,
                }
                all_citations.append(citation)
                
        logger.info(f"Successfully added {relevant_memos_count} highly relevant prior cases.")
    except Exception as kh_err:
        logger.warning(f"Knowledge Hub prior memo search/scoring failed (gracefully ignored): {kh_err}", exc_info=True)

    # 3. Search Regulatory Law Index for authoritative regulatory/statutory guidance (Phase 3)
    try:
        logger.info("Searching your-search-index index for legal authorities...")
        regulatory_res = retrieve_context(
            user_query=semantic_query,
            domain="your-search-index",
            domains=["your-search-index"],
            top_k=5,
            priority="regulatory",
            legal_priority=True,
        )
        
        # Check if the search execution failed with index missing or other 404 search errors
        search_status = regulatory_res.get("search_status")
        search_errors = regulatory_res.get("search_errors") or []
        
        is_missing_index = "not found" in "".join(search_errors).lower() or "404" in "".join(search_errors).lower() or search_status == "failed"
        
        if is_missing_index:
            logger.warning(
                "Regulatory law index search reported index missing or failed (gracefully proceeding with prior memos only). "
                f"Status: {search_status}. Errors: {search_errors}"
            )
        else:
            reg_text = regulatory_res.get("packed_context") or regulatory_res.get("kb_text") or ""
            if reg_text:
                all_kb_texts.append(f"### REGULATORY AND STATUTORY AUTHORITY\n{reg_text}")
                
            reg_citations = regulatory_res.get("citations") or []
            for cit in reg_citations:
                cit_copy = dict(cit)
                cit_copy["source_type"] = "regulatory"
                cit_copy["sourceType"] = "regulatory"
                all_citations.append(cit_copy)
                
    except Exception as reg_err:
        logger.warning(f"Regulatory search failed with unhandled exception (gracefully proceeding): {reg_err}", exc_info=True)

    # Deduplicate citations
    unique_citations = []
    seen = set()
    for cit in all_citations:
        src = cit.get("source") or cit.get("title") or str(cit)
        if src not in seen:
            seen.add(src)
            unique_citations.append(cit)

    packed_results = "\n\n---\n\n".join(all_kb_texts)
    
    return {
        "search_results": packed_results,
        "citations": unique_citations[:15],
        "topics_searched": [semantic_query],
    }


# -------------------------------------------------------------------------
# Semantic Prior Case Helpers (Phase 2)
# -------------------------------------------------------------------------

def build_tax_case_signature(
    *,
    subject_line: str,
    memo_prompt: str,
    chat_history: List[Dict[str, Any]],
    attachments_text: str,
    focus_jurisdictions: List[str],
    focus_tax_types: Optional[List[str]] = None,
) -> Dict[str, Any]:
    """
    Builds a high-fidelity, structured tax case signature representing the current tax matter
    using a fast_json LLM purpose execution.
    """
    system_prompt = (
        "You are a senior tax technology AI. Your task is to analyze the tax query details and generate "
        "a highly precise, structured representation of the current tax case (a Case Signature) in JSON format.\n"
        "Your response must be a single, valid JSON object with the following fields:\n"
        "- jurisdictions: List of strings (countries or regions involved)\n"
        "- tax_types: List of strings (types of taxes involved, e.g., Corporate Income Tax, WHT, VAT)\n"
        "- tax_topics: List of strings (specific tax topics, e.g., Participation Exemption, Transfer Pricing, Motive Test)\n"
        "- transaction_pattern: String (short summary of the transaction structure)\n"
        "- income_types: List of strings (types of income, e.g., Dividends, Capital Gains, Interest)\n"
        "- legal_tests: List of strings (legal or statutory tests relevant, e.g., Motive test, Asset test)\n"
        "- key_facts: List of strings (pivotal factual points of the current client's situation)\n"
        "- risk_points: List of strings (anti-abuse, substance, or recharacterization risks)\n"
        "- semantic_search_query: String (a dense, optimized keyword/semantic query to search a Knowledge Hub "
        "document index for similar prior cases. DO NOT include client-specific names in the query.)"
    )

    history_str = ""
    for msg in chat_history:
        history_str += f"{msg.get('role', 'user')}: {msg.get('content', '')}\n"

    user_prompt = (
        f"Subject Line: {subject_line}\n"
        f"Memo Prompt/Instructions: {memo_prompt}\n"
        f"Focus Jurisdictions: {focus_jurisdictions}\n"
        f"Focus Tax Types: {focus_tax_types}\n\n"
        f"Conversation History:\n{history_str[:4000]}\n\n"
        f"Attachments Context (truncated):\n{attachments_text[:3000]}\n"
    )

    try:
        response_text = chat_for_purpose(
            purpose="fast_json",
            system=system_prompt,
            user=user_prompt,
            json_mode=True,
            temperature=0.1,
        )
        return json.loads(response_text)
    except Exception as e:
        logger.warning(f"Failed to build case signature: {e}. Falling back to default values.", exc_info=True)
        # Create a robust fallback signature
        query_terms = list(focus_jurisdictions) + (focus_tax_types or []) + [subject_line]
        query_str = " ".join([q for q in query_terms if q])
        return {
            "jurisdictions": focus_jurisdictions,
            "tax_types": focus_tax_types or [],
            "tax_topics": [subject_line],
            "transaction_pattern": subject_line,
            "income_types": [],
            "legal_tests": [],
            "key_facts": [],
            "risk_points": [],
            "semantic_search_query": query_str,
        }


def score_prior_memo_relevance(
    case_signature: Dict[str, Any],
    prior_memo_content: str,
    prior_memo_metadata: Dict[str, Any],
) -> Dict[str, Any]:
    """
    Scores the relevance of a candidate prior memo against the current case signature,
    and returns copy-protection instructions to ensure prior facts don't leak.
    """
    system_prompt = (
        "You are an elite tax risk management AI. Your job is to compare a candidate prior-case tax memo "
        "against the structured signature of a new, current tax case to score its relevance and provide "
        "strict copy-protection instructions.\n"
        "Your response must be a single, valid JSON object with the following fields:\n"
        "- relevance_score: Float between 0.0 and 1.0 (indicating factual/legal matching relevance)\n"
        "- reason: String (reasoning explaining why it is or is not highly relevant)\n"
        "- recommended_usage: String (concrete advice on how the reasoning can be used, or if it should be avoided)\n"
        "- copy_protection_facts: List of strings (specific client names, subsidiary names, transaction-specific amounts, "
        "transaction-specific dates, and entities found in the prior memo that MUST NEVER be copied or leaked.)"
    )

    user_prompt = (
        f"New Case Signature:\n{json.dumps(case_signature, indent=2)}\n\n"
        f"Prior Memo Title: {prior_memo_metadata.get('title', 'Unknown')}\n"
        f"Prior Memo Content (truncated):\n{prior_memo_content[:12000]}\n"
    )

    try:
        response_text = chat_for_purpose(
            purpose="fast_json",
            system=system_prompt,
            user=user_prompt,
            json_mode=True,
            temperature=0.1,
        )
        return json.loads(response_text)
    except Exception as e:
        logger.warning(f"Failed to score prior memo relevance: {e}. Falling back to default low score.", exc_info=True)
        return {
            "relevance_score": 0.50,
            "reason": "Failed to score relevance programmatically.",
            "recommended_usage": "Treat with extreme caution; prioritize regulatory law index instead.",
            "copy_protection_facts": ["All names, numbers, dates, and entities from this prior memo"],
        }


# -------------------------------------------------------------------------
# Document Conversion Helper
# -------------------------------------------------------------------------
# -------------------------------------------------------------------------

def generate_tax_memo_docx_from_markdown(
    memo_markdown: str,
    *,
    recipient_name: str,
    consultant_name: str,
    subject_line: str,
    memo_date: Optional[str] = None,
):
    """
    Wrapper for word_document_generator.
    """
    from app.tax_velocity.services.docx_generator import markdown_to_docx
    
    memo_date = memo_date or datetime.now().strftime("%Y-%m-%d")
    header_fields = {
        "to": recipient_name,
        "from": consultant_name,
        "date": memo_date,
        "subject": subject_line,
    }

    return markdown_to_docx(
        memo_markdown,
        title="Tax Memo",
        header_fields=header_fields,
    )


# -------------------------------------------------------------------------
# Internal Helpers
# -------------------------------------------------------------------------

def _build_system_prompt(request: TaxMemoRequest) -> str:
    current_date = datetime.now().strftime("%Y-%m-%d")
    tax_year = datetime.now().year
    
    try:
        template = Template(TAX_MEMO_GENERATION_PROMPT)
        return template.render(
            CURRENT_DATE=current_date,
            TAX_YEAR=tax_year,
            JURISDICTIONS=", ".join(request.focus_jurisdictions) if request.focus_jurisdictions else "All",
            CLIENT_NAME=request.client_name,
        )
    except Exception:
        return f"You are a tax expert. Current date: {current_date}. Client: {request.client_name}."


def _build_user_prompt(
    request: TaxMemoRequest,
    chat_history: List[Dict[str, Any]],
    context: Dict[str, Any],
    attachments_text: str,
) -> str:
    # Segregate the Knowledge Hub search results by type
    search_results = context.get('search_results', '')
    
    # Extract segments based on our headers from enrich_context_with_kb_search
    prior_memo_sections = []
    regulatory_sections = []
    
    import re
    # Match segments split by ---
    segments = re.split(r'\n\s*---\s*\n', search_results)
    for seg in segments:
        seg = seg.strip()
        if not seg:
            continue
        if "PRIOR MEMO REFERENCE" in seg:
            prior_memo_sections.append(seg)
        elif "REGULATORY AND STATUTORY AUTHORITY" in seg:
            # Strip the header to pack it under our explicit prompt sections
            cleaned_seg = seg.replace("### REGULATORY AND STATUTORY AUTHORITY\n", "").replace("### REGULATORY AND STATUTORY AUTHORITY", "")
            regulatory_sections.append(cleaned_seg)
        else:
            # Default fallback/other context (like previous context)
            regulatory_sections.append(seg)

    prior_memo_context = "\n\n---\n\n".join(prior_memo_sections) if prior_memo_sections else "No prior-case tax memos found."
    regulatory_context = "\n\n---\n\n".join(regulatory_sections) if regulatory_sections else "No regulatory authority context available."

    return f"""Generate a comprehensive tax memorandum in JSON format.

################################################################################
SECTION 1: CURRENT CLIENT FACTS & CONTEXT
################################################################################
**CLIENT DETAILS:**
- Name: {request.client_name}
- Entity: {request.client_entity}
- Subject: {request.subject_line}
- Focus Jurisdictions: {request.focus_jurisdictions}
- Focus Tax Types: {request.focus_tax_types}

**ADDITIONAL CLIENT CONTEXT:**
{request.additional_context or 'None'}

**CONVERSATION HISTORY:**
{_format_chat_history(chat_history)}

################################################################################
SECTION 2: ATTACHMENTS (Supporting Facts)
################################################################################
{attachments_text or 'No attachment documents provided.'}

################################################################################
SECTION 3: REGULATORY AUTHORITY CONTEXT (Primary Legal Source of Truth)
################################################################################
{regulatory_context}

################################################################################
SECTION 4: PRIOR TAX MEMO / KNOWLEDGE HUB CONTEXT (Prior Case Reference Only)
################################################################################
{prior_memo_context}

################################################################################
CRITICAL EXECUTION AND COPY-PROTECTION RULES:
################################################################################
1. **Fact Priority & Source of Truth:**
   - Use Section 1 (Current Client Facts) and Section 2 (Attachments) as your absolute source of truth for all facts, names, dates, amounts, and entities in this new tax memo.
   
2. **Prior Memo is Reference, NOT a Template:**
   - Section 4 contains prior-case tax memos from the Knowledge Hub. These are provided ONLY as reference material for legal reasoning frameworks and structural patterns.
   - Do NOT treat them as templates to copy or fill in, unless the user's prompt explicitly asks you to use them as a direct template.
   - Do NOT copy any client names, entity structures, transaction dates, or currency amounts from Section 4 into the new memo.
   
3. **Strict Copy-Protection & Leak Prevention:**
   - Read the "STRICT COPY PROTECTION RULES" listed under each prior memo in Section 4.
   - You MUST ensure none of those prior client facts, low-tax jurisdictions of previous engagement, or transaction sizes leak into your final output.
   - Treat the prior memo as a passive analytical blueprint, never as the source of truth for the current client's situation.

################################################################################
DOCX CREATION SKILL CONTRACT:
################################################################################
{_docx_skill_prompt_block()}

################################################################################
REQUIREMENT:
################################################################################
Return ONE single valid JSON object conforming exactly to the `TaxMemoData` schema.
Ensure all statutory and case law citations are precise, formatted properly, and verified.
Use ISO dates (YYYY-MM-DD).
"""


def _format_chat_history(chat_history: List[Dict[str, Any]]) -> str:
    formatted = []
    for msg in chat_history:
        role = msg.get("role", "unknown")
        content = msg.get("content", "")
        formatted.append(f"[{role.upper()}]: {content}")
    return "\n\n".join(formatted)


def _render_memo_template(memo_data: TaxMemoData) -> str:
    try:
        template = Template(TAX_MEMO_TEMPLATE)
        # Convert Pydantic to dict, handling enums
        data_dict = memo_data.model_dump(mode="json")
        
        # Ensure fallback defaults for header fields if missing
        if not data_dict.get("memo_date"):
            data_dict["memo_date"] = datetime.now().strftime("%Y-%m-%d")
            
        return template.render(**data_dict)
    except Exception as e:
        logger.error(f"Template rendering failed: {e}")
        return str(memo_data.model_dump_json(indent=2))
