"""
Knowledge Hub API endpoints
"""
import logging
from fastapi import APIRouter, HTTPException, UploadFile, File, Form, Depends
from fastapi.responses import JSONResponse
from typing import List, Optional

from app.schemas.knowledge_hub import (
    DocumentUploadResponse,
    DocumentListResponse,
    DocumentMetadata,
    DocumentConfirmRequest,
    DocumentDetailResponse,
    DocumentStatus,
    Domain,
)
from app.tax_velocity.services.knowledge_hub_service import knowledge_hub_service
from app.tax_velocity.services.knowledge_hub_service import KnowledgeHubError
from app.tax_velocity.services.knowledge_hub_index import knowledge_hub_index
from app.core.config import settings

logger = logging.getLogger(__name__)
router = APIRouter()

ALLOWED_EXTENSIONS = {"pdf", "docx", "doc", "pptx", "ppt", "txt", "md", "csv", "xlsx", "xls"}
MAX_UPLOAD_BYTES = int(getattr(settings, "KNOWLEDGE_HUB_MAX_UPLOAD_BYTES", 25 * 1024 * 1024))


# Simple user ID extraction (in production, use proper authentication)
async def get_current_user_id() -> str:
    """
    Get current user ID from request
    TODO: Replace with actual authentication
    """
    # For now, return a default user ID
    # In production, extract from JWT token or session
    return "default_user"


@router.post("/upload", response_model=DocumentUploadResponse)
async def upload_document(
    file: UploadFile = File(...),
    user_id: str = Depends(get_current_user_id),
):
    """
    Upload a document for evaluation
    
    - Accepts: PDF, DOCX, PPTX, TXT files
    - Brain will evaluate and return summary/insights
    - User must confirm before adding to knowledge base
    """
    try:
        # Validate file type
        if not file.filename:
            raise HTTPException(status_code=400, detail="No filename provided")
        
        file_ext = file.filename.rsplit('.', 1)[-1].lower()
        
        if file_ext not in ALLOWED_EXTENSIONS:
            raise HTTPException(
                status_code=400,
                detail=f"Unsupported file type. Allowed: {', '.join(sorted(ALLOWED_EXTENSIONS))}"
            )
        
        # Read file content
        content = await file.read()
        file_size = len(content)
        
        if file_size == 0:
            raise HTTPException(status_code=400, detail="File is empty")
        if file_size > MAX_UPLOAD_BYTES:
            raise HTTPException(status_code=413, detail="File is too large for Knowledge Hub upload")
        
        # Process upload
        logger.info(f"Processing upload: {file.filename} ({file_size} bytes)")
        document_id, evaluation = await knowledge_hub_service.process_upload(
            file_content=content,
            filename=file.filename,
            uploader_id=user_id,
        )
        
        return DocumentUploadResponse(
            document_id=document_id,
            filename=file.filename,
            file_size=file_size,
            status=DocumentStatus.PENDING,
            message=f"Document processed successfully. Please review and confirm."
        )
        
    except HTTPException:
        raise
    except KnowledgeHubError as e:
        status_code = 400 if e.code in {"empty_text", "empty_chunks", "parse_failed"} else 500
        raise HTTPException(status_code=status_code, detail=e.safe_message)
    except Exception as e:
        logger.error("Upload failed", exc_info=True)
        raise HTTPException(status_code=500, detail="Upload failed")


@router.get("/documents", response_model=DocumentListResponse)
async def list_documents(
    user_id: str = Depends(get_current_user_id),
):
    """
    Get all documents uploaded by the current user
    
    Returns both pending and confirmed documents
    """
    try:
        documents = knowledge_hub_service.get_user_documents(user_id, include_confirmed=True)
        
        return DocumentListResponse(
            documents=documents,
            total=len(documents)
        )
        
    except Exception as e:
        logger.error(f"Failed to list documents: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/documents/{document_id}", response_model=DocumentDetailResponse)
async def get_document_detail(
    document_id: str,
    user_id: str = Depends(get_current_user_id),
):
    """
    Get detailed information about a specific document
    """
    try:
        detail = knowledge_hub_service.get_document_detail(document_id, user_id)
        
        if not detail:
            raise HTTPException(status_code=404, detail="Document not found")
        
        # Build metadata
        evaluation_data = detail.get("evaluation", {})
        from app.schemas.knowledge_hub import DocumentEvaluation
        
        metadata = DocumentMetadata(
            document_id=detail["document_id"],
            filename=detail["filename"],
            file_size=detail["file_size"],
            file_type=detail["file_type"],
            upload_date=detail["upload_date"],
            uploader_id=detail["uploader_id"],
            status=DocumentStatus(detail["status"]),
            domains=[Domain(d) for d in evaluation_data.get("detected_domains", [])],
            evaluation=DocumentEvaluation(**evaluation_data) if evaluation_data else None,
        )
        
        # Get chunk previews (first 3 chunks)
        chunks = detail.get("chunks", [])
        chunks_preview = chunks[:3] if chunks else None
        
        return DocumentDetailResponse(
            metadata=metadata,
            full_text=detail.get("full_text"),
            chunks_preview=chunks_preview,
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to get document detail: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/documents/{document_id}/confirm")
async def confirm_document(
    document_id: str,
    request: DocumentConfirmRequest,
    user_id: str = Depends(get_current_user_id),
):
    """
    Confirm document evaluation and add to knowledge base
    
    - User must select which domains apply
    - Document will be indexed into Azure AI Search
    - Once confirmed, it becomes part of the Brain's knowledge
    """
    try:
        if request.document_id != document_id:
            raise HTTPException(status_code=400, detail="Document ID mismatch")
        
        if not request.selected_domains:
            raise HTTPException(status_code=400, detail="At least one domain must be selected")
        
        success = await knowledge_hub_service.confirm_document(
            document_id=document_id,
            uploader_id=user_id,
            selected_domains=request.selected_domains,
        )
        
        if not success:
            code = getattr(knowledge_hub_service, "last_error_code", None)
            message = getattr(knowledge_hub_service, "last_error_message", None) or "Failed to confirm document"
            status_code = 403 if code in {"index_permission", "search_auth"} else 500
            raise HTTPException(status_code=status_code, detail=message)
        
        return JSONResponse(
            status_code=200,
            content={
                "message": "Document confirmed and added to knowledge base",
                "document_id": document_id,
                "status": "confirmed"
            }
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error("Failed to confirm document", exc_info=True)
        raise HTTPException(status_code=500, detail="Failed to confirm document")


@router.delete("/documents/{document_id}")
async def delete_document(
    document_id: str,
    user_id: str = Depends(get_current_user_id),
):
    """
    Delete a document (pending or confirmed)
    
    - Removes from pending storage or Azure Search
    - Cannot be undone
    """
    try:
        success = knowledge_hub_service.delete_document(document_id, user_id)
        
        if not success:
            raise HTTPException(status_code=404, detail="Document not found or unauthorized")
        
        return JSONResponse(
            status_code=200,
            content={
                "message": "Document deleted successfully",
                "document_id": document_id
            }
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to delete document: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/initialize-index")
async def initialize_index():
    """
    Initialize the Azure Search index for Knowledge Hub
    
    - Creates the index if it doesn't exist
    - Should be called during setup/deployment
    """
    try:
        if not knowledge_hub_index.is_configured():
            raise HTTPException(
                status_code=500,
                detail="Azure Search is not configured. Please set AZ_SEARCH_ENDPOINT and AZ_SEARCH_API_KEY"
            )
        
        success = knowledge_hub_index.create_index_if_not_exists()
        
        if not success:
            raise HTTPException(status_code=500, detail="Failed to create index")
        
        return JSONResponse(
            status_code=200,
            content={
                "message": "Knowledge Hub index initialized successfully",
                "index_name": getattr(knowledge_hub_index, "index_name", "knowledge_hub")
            }
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to initialize index: {e}")
        raise HTTPException(status_code=500, detail=str(e))
