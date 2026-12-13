"""
Knowledge Hub service - handles document upload, evaluation, and indexing
"""
import logging
import json
import uuid
from datetime import datetime
from pathlib import Path
from typing import List, Dict, Any, Optional, Tuple

from app.schemas.knowledge_hub import (
    DocumentEvaluation,
    DocumentMetadata,
    DocumentStatus,
    Domain,
)
from app.utils.document_processor import (
    extract_text_from_file,
    chunk_text,
    get_file_type,
)
from app.tax_velocity.services.knowledge_hub_index import knowledge_hub_index
from app.core.llm_client import chat
from app.core.config import settings

logger = logging.getLogger(__name__)

TAX_WORKSTREAM_LABELS = {
    "tax_general": Domain.TAX_GENERAL,
    "dutch_cit": Domain.DUTCH_CIT,
    "withholding_tax": Domain.WITHHOLDING_TAX,
    "vat_indirect_tax": Domain.VAT_INDIRECT_TAX,
    "transfer_pricing": Domain.TRANSFER_PRICING,
    "international_tax": Domain.INTERNATIONAL_TAX,
    "eu_tax": Domain.EU_TAX,
    "pillar_two": Domain.PILLAR_TWO,
    "employment_tax": Domain.EMPLOYMENT_TAX,
    "private_client": Domain.PRIVATE_CLIENT,
    "ma_transaction_tax": Domain.MA_TRANSACTION_TAX,
    "real_estate_tax": Domain.REAL_ESTATE_TAX,
    "customs_excise": Domain.CUSTOMS_EXCISE,
    "environmental_energy_tax": Domain.ENVIRONMENTAL_ENERGY_TAX,
    "tax_incentives": Domain.TAX_INCENTIVES,
    "tax_accounting": Domain.TAX_ACCOUNTING,
    "compliance_filing": Domain.COMPLIANCE_FILING,
    "controversy": Domain.CONTROVERSY,
    "governance_risk": Domain.GOVERNANCE_RISK,
    "sector_tax": Domain.SECTOR_TAX,
    "entity_classification": Domain.ENTITY_CLASSIFICATION,
}

TAX_DOMAIN_ALIASES = {
    "tax": Domain.TAX_GENERAL,
    "general": Domain.TAX_GENERAL,
    "corporate income tax": Domain.DUTCH_CIT,
    "cit": Domain.DUTCH_CIT,
    "dutch corporate income tax": Domain.DUTCH_CIT,
    "dividend withholding tax": Domain.WITHHOLDING_TAX,
    "withholding tax": Domain.WITHHOLDING_TAX,
    "wht": Domain.WITHHOLDING_TAX,
    "vat": Domain.VAT_INDIRECT_TAX,
    "indirect tax": Domain.VAT_INDIRECT_TAX,
    "transfer pricing": Domain.TRANSFER_PRICING,
    "tp": Domain.TRANSFER_PRICING,
    "international tax": Domain.INTERNATIONAL_TAX,
    "tax treaties": Domain.INTERNATIONAL_TAX,
    "eu tax": Domain.EU_TAX,
    "pillar two": Domain.PILLAR_TWO,
    "pillar 2": Domain.PILLAR_TWO,
    "employment tax": Domain.EMPLOYMENT_TAX,
    "wage tax": Domain.EMPLOYMENT_TAX,
    "private client": Domain.PRIVATE_CLIENT,
    "personal income tax": Domain.PRIVATE_CLIENT,
    "m&a tax": Domain.MA_TRANSACTION_TAX,
    "transaction tax": Domain.MA_TRANSACTION_TAX,
    "restructuring": Domain.MA_TRANSACTION_TAX,
    "real estate tax": Domain.REAL_ESTATE_TAX,
    "customs": Domain.CUSTOMS_EXCISE,
    "excise": Domain.CUSTOMS_EXCISE,
    "environmental tax": Domain.ENVIRONMENTAL_ENERGY_TAX,
    "energy tax": Domain.ENVIRONMENTAL_ENERGY_TAX,
    "tax incentives": Domain.TAX_INCENTIVES,
    "innovation": Domain.TAX_INCENTIVES,
    "tax accounting": Domain.TAX_ACCOUNTING,
    "tax compliance": Domain.COMPLIANCE_FILING,
    "filing support": Domain.COMPLIANCE_FILING,
    "tax controversy": Domain.CONTROVERSY,
    "audit defense": Domain.CONTROVERSY,
    "governance": Domain.GOVERNANCE_RISK,
    "tax control framework": Domain.GOVERNANCE_RISK,
    "sector tax": Domain.SECTOR_TAX,
    "entity classification": Domain.ENTITY_CLASSIFICATION,
}


def _normalize_tax_domain(value: str) -> Domain:
    key = (value or "").strip().lower().replace("-", "_").replace(" ", "_")
    if key in TAX_WORKSTREAM_LABELS:
        return TAX_WORKSTREAM_LABELS[key]
    alias_key = (value or "").strip().lower()
    if alias_key in TAX_DOMAIN_ALIASES:
        return TAX_DOMAIN_ALIASES[alias_key]
    return Domain.TAX_GENERAL

# Storage paths
PENDING_DOCS_DIR = Path("data/knowledge_hub/pending")
PENDING_DOCS_DIR.mkdir(parents=True, exist_ok=True)

METADATA_FILE = PENDING_DOCS_DIR / "metadata.json"


class KnowledgeHubError(Exception):
    """Safe Knowledge Hub error with a user-facing message."""

    def __init__(self, message: str, *, code: str = "knowledge_hub_error"):
        super().__init__(message)
        self.safe_message = message
        self.code = code


class KnowledgeHubService:
    """Service for managing Knowledge Hub documents"""
    
    def __init__(self):
        self.last_error_code: Optional[str] = None
        self.last_error_message: Optional[str] = None
        self._ensure_metadata_file()

    def _set_error(self, code: str, message: str) -> None:
        self.last_error_code = code
        self.last_error_message = message
    
    def _ensure_metadata_file(self):
        """Ensure metadata file exists"""
        if not METADATA_FILE.exists():
            with open(METADATA_FILE, 'w') as f:
                json.dump({}, f)
    
    def _load_metadata(self) -> Dict[str, Dict[str, Any]]:
        """Load all pending document metadata"""
        try:
            with open(METADATA_FILE, 'r') as f:
                return json.load(f)
        except Exception as e:
            logger.error(f"Failed to load metadata: {e}")
            return {}
    
    def _save_metadata(self, metadata: Dict[str, Dict[str, Any]]):
        """Save pending document metadata"""
        try:
            with open(METADATA_FILE, 'w') as f:
                json.dump(metadata, f, indent=2, default=str)
        except Exception as e:
            logger.error(f"Failed to save metadata: {e}")
    
    async def process_upload(
        self,
        file_content: bytes,
        filename: str,
        uploader_id: str,
    ) -> Tuple[str, DocumentEvaluation]:
        """
        Process uploaded document: extract text, evaluate, and prepare for confirmation
        
        Args:
            file_content: Raw file bytes
            filename: Original filename
            uploader_id: User ID
        
        Returns:
            Tuple of (document_id, evaluation)
        """
        document_id = str(uuid.uuid4())
        file_type = get_file_type(filename)
        safe_filename = Path(filename).name
        self.last_error_code = None
        self.last_error_message = None
        
        # Save file temporarily
        temp_file_path = PENDING_DOCS_DIR / f"{document_id}_{safe_filename}"
        with open(temp_file_path, 'wb') as f:
            f.write(file_content)
        
        try:
            # Extract text
            logger.info(f"Extracting text from {filename}")
            full_text = extract_text_from_file(str(temp_file_path), file_type)
            
            if not full_text or len(full_text.strip()) < 50:
                raise KnowledgeHubError("Document did not contain enough extractable text.", code="empty_text")
            
            # Chunk the text
            logger.info(f"Chunking document {filename}")
            chunks = chunk_text(full_text, chunk_size=1000, overlap=200)
            chunk_texts = [chunk[0] for chunk in chunks]
            if not chunk_texts:
                raise KnowledgeHubError("Document could not be split into searchable chunks.", code="empty_chunks")
            
            # Evaluate with LLM
            logger.info(f"Evaluating document {filename}")
            evaluation = await self._evaluate_document(full_text, chunk_texts)
            
            # Store metadata
            metadata = {
                "document_id": document_id,
                "filename": safe_filename,
                "file_size": len(file_content),
                "file_type": file_type,
                "upload_date": datetime.utcnow().isoformat(),
                "uploader_id": uploader_id,
                "status": DocumentStatus.PENDING.value,
                "evaluation": {
                    "summary": evaluation.summary,
                    "key_insights": evaluation.key_insights,
                    "detected_domains": [d.value for d in evaluation.detected_domains],
                    "confidence_score": evaluation.confidence_score,
                    "chunk_count": evaluation.chunk_count,
                },
                "full_text": full_text,
                "chunks": chunk_texts,
            }
            
            all_metadata = self._load_metadata()
            all_metadata[document_id] = metadata
            self._save_metadata(all_metadata)
            
            logger.info(f"Successfully processed document {document_id}")
            return document_id, evaluation
            
        except Exception as e:
            # Clean up on error
            if temp_file_path.exists():
                try:
                    temp_file_path.unlink()
                except PermissionError:
                    logger.warning("Temporary upload cleanup deferred because the file is still locked.")
            if isinstance(e, KnowledgeHubError):
                self._set_error(e.code, e.safe_message)
                logger.error(f"Failed to process upload: {e.safe_message}")
                raise
            logger.error(f"Failed to process upload: {e}")
            raise KnowledgeHubError("Document upload processing failed.", code="parse_failed") from e
    
    async def _evaluate_document(
        self,
        full_text: str,
        chunks: List[str],
    ) -> DocumentEvaluation:
        """
        Use LLM to evaluate and summarize the document
        
        Args:
            full_text: Complete document text
            chunks: List of text chunks
        
        Returns:
            DocumentEvaluation with summary and insights
        """
        # Prepare text sample for evaluation (use first 8000 chars to stay within limits)
        text_sample = full_text[:8000] if len(full_text) > 8000 else full_text
        
        evaluation_prompt = f"""Analyze this document for the Company TaxVelocity source library and provide:
1. A concise summary (2-3 sentences)
2. 3-5 key insights or main points
3. Relevant tax workstream tags from this controlled list:
   tax_general, dutch_cit, withholding_tax, vat_indirect_tax, transfer_pricing,
   international_tax, eu_tax, pillar_two, employment_tax, private_client,
   ma_transaction_tax, real_estate_tax, customs_excise, environmental_energy_tax,
   tax_incentives, tax_accounting, compliance_filing, controversy,
   governance_risk, sector_tax, entity_classification
4. Your confidence in the tax metadata classification (0.0-1.0)

Document text:
{text_sample}

Respond in JSON format:
{{
  "summary": "...",
  "key_insights": ["insight 1", "insight 2", ...],
  "detected_domains": ["tax_workstream_1", "tax_workstream_2", ...],
  "confidence_score": 0.85
}}"""
        
        try:
            response = chat(
                system="You are a document analyst. Analyze documents and extract structured information. Always respond in valid JSON format.",
                user=evaluation_prompt,
                model=settings.BASE_MODEL,
                temperature=0.3,
                max_tokens=800,
                json_mode=True,
            )
            
            # Parse JSON response
            result = json.loads(response)
            
            # Map tax workstream strings to Domain enum
            detected_domains = []
            for domain_str in result.get("detected_domains", []):
                try:
                    detected_domains.append(_normalize_tax_domain(str(domain_str)))
                except Exception:
                    pass
            
            # Default to tax_general if no domains detected
            if not detected_domains:
                detected_domains = [Domain.TAX_GENERAL]
            
            return DocumentEvaluation(
                summary=result.get("summary", "Summary not available"),
                key_insights=result.get("key_insights", []),
                detected_domains=detected_domains,
                confidence_score=min(max(result.get("confidence_score", 0.5), 0.0), 1.0),
                chunk_count=len(chunks),
            )
            
        except Exception as e:
            logger.error(f"Failed to evaluate document: {e}")
            # Return default evaluation on error
            return DocumentEvaluation(
                summary="Document evaluation failed. Please review manually.",
                key_insights=["Automatic analysis unavailable"],
                detected_domains=[Domain.TAX_GENERAL],
                confidence_score=0.0,
                chunk_count=len(chunks),
            )
    
    def get_user_documents(self, uploader_id: str, include_confirmed: bool = True) -> List[DocumentMetadata]:
        """
        Get all documents for a user (pending and optionally confirmed)
        
        Args:
            uploader_id: User ID
            include_confirmed: Whether to include confirmed documents from Azure Search
        
        Returns:
            List of DocumentMetadata
        """
        documents = []
        
        # Get pending documents
        all_metadata = self._load_metadata()
        for doc_id, meta in all_metadata.items():
            if meta.get("uploader_id") == uploader_id:
                evaluation_data = meta.get("evaluation", {})
                documents.append(DocumentMetadata(
                    document_id=meta["document_id"],
                    filename=meta["filename"],
                    file_size=meta["file_size"],
                    file_type=meta["file_type"],
                    upload_date=datetime.fromisoformat(meta["upload_date"]),
                    uploader_id=meta["uploader_id"],
                    status=DocumentStatus(meta["status"]),
                    domains=[Domain(d) for d in evaluation_data.get("detected_domains", [])],
                    evaluation=DocumentEvaluation(**evaluation_data) if evaluation_data else None,
                    confirmed_date=datetime.fromisoformat(meta["confirmed_date"]) if meta.get("confirmed_date") else None,
                ))
        
        # Get confirmed documents from Azure Search
        if include_confirmed and knowledge_hub_index.is_configured():
            confirmed_docs = knowledge_hub_index.search_user_documents(uploader_id)
            for doc in confirmed_docs:
                # Check if already in pending list
                if not any(d.document_id == doc["document_id"] for d in documents):
                    documents.append(DocumentMetadata(
                        document_id=doc["document_id"],
                        filename=doc["filename"],
                        file_size=0,  # Not stored in index
                        file_type="",  # Not stored in index
                        upload_date=datetime.fromisoformat(doc["upload_date"].rstrip("Z")),
                        uploader_id=uploader_id,
                        status=DocumentStatus.CONFIRMED,
                        domains=[Domain(d) for d in doc["domains"]],
                        confirmed_date=datetime.fromisoformat(doc["upload_date"].rstrip("Z")),
                    ))
        
        # Sort by upload date descending
        documents.sort(key=lambda d: d.upload_date, reverse=True)
        return documents
    
    def get_document_detail(self, document_id: str, uploader_id: str) -> Optional[Dict[str, Any]]:
        """
        Get detailed information about a document
        
        Args:
            document_id: Document ID
            uploader_id: User ID for authorization
        
        Returns:
            Document details or None if not found/unauthorized
        """
        all_metadata = self._load_metadata()
        meta = all_metadata.get(document_id)
        
        if not meta or meta.get("uploader_id") != uploader_id:
            return None
        
        return meta
    
    async def confirm_document(
        self,
        document_id: str,
        uploader_id: str,
        selected_domains: List[Domain],
    ) -> bool:
        """
        Confirm document and index it into Azure Search
        
        Args:
            document_id: Document ID
            uploader_id: User ID for authorization
            selected_domains: User-selected domains
        
        Returns:
            True if successful, False otherwise
        """
        # Get document metadata
        all_metadata = self._load_metadata()
        meta = all_metadata.get(document_id)
        
        if not meta or meta.get("uploader_id") != uploader_id:
            logger.error(f"Document {document_id} not found or unauthorized")
            return False
        
        if meta.get("status") == DocumentStatus.CONFIRMED.value:
            logger.warning(f"Document {document_id} already confirmed")
            return True
        
        try:
            # Index into Azure Search
            success = knowledge_hub_index.index_document_chunks(
                document_id=document_id,
                chunks=meta["chunks"],
                domains=[d.value for d in selected_domains],
                uploader_id=uploader_id,
                original_filename=meta["filename"],
                summary=meta["evaluation"]["summary"],
            )
            
            if not success:
                self._set_error(
                    getattr(knowledge_hub_index, "last_error_code", None) or "index_failed",
                    getattr(knowledge_hub_index, "last_error_message", None) or "Failed to index document.",
                )
                logger.error(f"Failed to index document {document_id}")
                return False
            
            # Update status
            meta["status"] = DocumentStatus.CONFIRMED.value
            meta["confirmed_date"] = datetime.utcnow().isoformat()
            meta["domains"] = [d.value for d in selected_domains]
            
            # Remove full text and chunks to save space (already in Azure Search)
            meta.pop("full_text", None)
            meta.pop("chunks", None)
            
            all_metadata[document_id] = meta
            self._save_metadata(all_metadata)
            
            # Clean up temporary file
            temp_file = PENDING_DOCS_DIR / f"{document_id}_{meta['filename']}"
            if temp_file.exists():
                temp_file.unlink()
            
            logger.info(f"Successfully confirmed document {document_id}")
            return True
            
        except Exception as e:
            self._set_error("confirm_failed", "Document confirmation failed.")
            logger.error(f"Failed to confirm document: {e}")
            return False
    
    def delete_document(self, document_id: str, uploader_id: str) -> bool:
        """
        Delete a document (pending or confirmed)
        
        Args:
            document_id: Document ID
            uploader_id: User ID for authorization
        
        Returns:
            True if successful, False otherwise
        """
        all_metadata = self._load_metadata()
        meta = all_metadata.get(document_id)
        
        if not meta or meta.get("uploader_id") != uploader_id:
            logger.error(f"Document {document_id} not found or unauthorized")
            return False
        
        try:
            # If confirmed, delete from Azure Search
            if meta.get("status") == DocumentStatus.CONFIRMED.value:
                knowledge_hub_index.delete_document(document_id, uploader_id)
            
            # Delete temporary file
            temp_file = PENDING_DOCS_DIR / f"{document_id}_{meta['filename']}"
            if temp_file.exists():
                temp_file.unlink()
            
            # Remove from metadata
            del all_metadata[document_id]
            self._save_metadata(all_metadata)
            
            logger.info(f"Successfully deleted document {document_id}")
            return True
            
        except Exception as e:
            logger.error(f"Failed to delete document: {e}")
            return False


# Global service instance
knowledge_hub_service = KnowledgeHubService()
