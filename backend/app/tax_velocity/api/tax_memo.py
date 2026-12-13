"""
Tax Memo API Endpoints
Handles tax memorandum generation requests
"""

from datetime import datetime
from typing import Optional, List
from fastapi import APIRouter, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from app.tax_velocity.services.tax_memo_generator import (
    generate_tax_memo_from_conversation,
    extract_memo_metadata,
)
from app.tax_velocity.services.docx_generator import (
    markdown_to_docx,
    validate_docx_with_skill,
)


router = APIRouter()


class TaxMemoGenerateRequest(BaseModel):
    """Request to generate a tax memo from conversation"""
    conversation_history: List[dict] = Field(..., description="Chat history messages")
    client_name: str = Field(default="Client", description="Client name")
    subject_line: str = Field(default="Tax Analysis and Recommendations", description="Subject line for memo")
    memo_prompt: str = Field(default="", description="Additional memo drafting prompt/instructions")
    focus_jurisdictions: List[str] = Field(default_factory=list, description="Jurisdictions to focus on")
    focus_tax_types: List[str] = Field(default_factory=list, description="Tax types to focus on")
    context_json: str = Field(default="", description="Additional context from knowledge base")
    attachments_text: str = Field(default="", description="Attached documents text")
    include_chat_context: bool = Field(default=True, description="Include chat history in memo generation")
    include_attachments: bool = Field(default=True, description="Include parsed attachments in memo generation")
    force_regulatory_index: bool = Field(default=True, description="Force retrieval from your-search-index index")
    preparer_name: str = Field(default="COMPANY ADVISORY Tax", description="Preparer name for the memo header")
    format: str = Field(default="docx", description="Output format: 'docx' or 'markdown'")


class TaxMemoGenerateResponse(BaseModel):
    """Response from memo generation"""
    success: bool
    memo_content: Optional[str] = None
    metadata: Optional[dict] = None
    error: Optional[str] = None


@router.post("/generate")
async def generate_memo_endpoint(request: TaxMemoGenerateRequest):
    """
    Generate a tax memorandum from conversation history.
    
    This endpoint takes a conversation history and generates a comprehensive
    tax memorandum with automatic knowledge base enrichment. The system will:
    1. Extract key tax topics from the conversation
    2. Perform targeted searches in Azure AI Search and local KB
    3. Enrich the memo with authoritative sources and citations
    4. Generate a professionally formatted Word document
    
    By default returns a Word document (.docx), but can also return markdown 
    if format='markdown'.
    """
    try:
        import logging
        logger = logging.getLogger(__name__)
        effective_chat_history = (
            request.conversation_history if request.include_chat_context else []
        )
        effective_attachments_text = (
            request.attachments_text if request.include_attachments else ""
        )
        if (
            not effective_chat_history
            and not request.memo_prompt.strip()
            and not effective_attachments_text.strip()
        ):
            return TaxMemoGenerateResponse(
                success=False,
                error=(
                    "No memo inputs provided. Enable chat context, include attachments, "
                    "or provide a memo prompt."
                ),
            )
        logger.info(f"🔖 Generating tax memo for client: {request.client_name}")
        logger.info(f"   Conversation length: {len(effective_chat_history)} messages")
        logger.info(f"   Focus: {request.focus_jurisdictions or 'All'} | {request.focus_tax_types or 'All tax types'}")
        logger.info(
            "   Options: include_chat=%s include_attachments=%s force_regulatory_index=%s",
            request.include_chat_context,
            request.include_attachments,
            request.force_regulatory_index,
        )
        
        # Generate memo markdown with automatic KB enrichment
        memo_markdown = await generate_tax_memo_from_conversation(
            client_name=request.client_name,
            subject_line=request.subject_line,
            chat_history=effective_chat_history,
            context_json=request.context_json,
            attachments_text=effective_attachments_text,
            memo_prompt=request.memo_prompt,
            focus_jurisdictions=request.focus_jurisdictions if request.focus_jurisdictions else None,
            focus_tax_types=request.focus_tax_types if request.focus_tax_types else None,
            skip_kb_enrichment=False,  # Enable automatic KB enrichment
            force_regulatory_index=request.force_regulatory_index,
        )
        
        logger.info(f"✅ Memo generated successfully ({len(memo_markdown)} chars)")
        
        # Check if LLM/KB returned an error message
        if memo_markdown.startswith("Error"):
            return TaxMemoGenerateResponse(
                success=False,
                error=memo_markdown
            )
        
        # Return format based on request
        if request.format == "markdown":
            metadata = extract_memo_metadata(memo_markdown)
            return TaxMemoGenerateResponse(
                success=True,
                memo_content=memo_markdown,
                metadata=metadata,
            )
        
        # Default: return Word document
        try:
            docx_buffer = markdown_to_docx(
                markdown_text=memo_markdown,
                title=f"Tax Memorandum: {request.subject_line}",
                header_fields={
                    "to": request.client_name,
                    "from": request.preparer_name,
                    "date": datetime.now().strftime("%Y-%m-%d"),
                    "subject": request.subject_line,
                },
            )
            docx_qa = validate_docx_with_skill(docx_buffer)
            if docx_qa.status == "failed":
                raise RuntimeError(docx_qa.detail)
        except Exception as docx_error:
            import re
            logger.error(f"Failed to convert markdown to DOCX: {docx_error}", exc_info=True)
            # Sanitize error message to avoid exposing internal filesystem paths
            err_msg = str(docx_error)
            err_msg = re.sub(r"[a-zA-Z]:\\[\\\w\s.-]+", "...", err_msg)
            err_msg = re.sub(r"/[/\w\s.-]+", "...", err_msg)
            raise HTTPException(
                status_code=500,
                detail=f"Word document conversion failed: {err_msg}"
            )
        
        # Generate filename
        from datetime import datetime
        timestamp = datetime.now().strftime("%Y%m%d")
        client_slug = request.client_name.replace(" ", "_").replace("/", "-")[:30]
        filename = f"Tax_Memo_{client_slug}_{timestamp}.docx"
        qa_detail_header = "".join(
            ch if 32 <= ord(ch) < 127 else " " for ch in docx_qa.detail
        )[:200]
        
        return StreamingResponse(
            docx_buffer,
            media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            headers={
                "Content-Disposition": f'attachment; filename="{filename}"',
                "X-DOCX-Skill-QA": docx_qa.status,
                "X-DOCX-Skill-QA-Detail": qa_detail_header,
            }
        )
        
    except HTTPException:
        # Re-raise HTTPExceptions so they are handled by FastAPI natively
        raise
    except Exception as e:
        import re
        import logging
        logger = logging.getLogger(__name__)
        logger.error(f"Tax memo generation failed: {str(e)}", exc_info=True)
        # Sanitize error message
        err_msg = str(e)
        err_msg = re.sub(r"[a-zA-Z]:\\[\\\w\s.-]+", "...", err_msg)
        err_msg = re.sub(r"/[/\w\s.-]+", "...", err_msg)
        
        raise HTTPException(
            status_code=500,
            detail=f"Failed to generate tax memo: {err_msg}"
        )
