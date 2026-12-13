"""
Pydantic schemas for Knowledge Hub feature
"""
from pydantic import BaseModel, Field
from typing import List, Optional, Dict, Any
from datetime import datetime
from enum import Enum


class DocumentStatus(str, Enum):
    """Document processing status"""
    PENDING = "pending"  # Uploaded, awaiting user confirmation
    CONFIRMED = "confirmed"  # User confirmed, indexed in Azure Search
    REJECTED = "rejected"  # User rejected the evaluation


class Domain(str, Enum):
    """Tax-native workstreams for document classification.

    Legacy generic values are kept so existing stored metadata can still load,
    but new uploads should classify into the tax-specific values below.
    """
    TAX = "tax"
    TAX_GENERAL = "tax_general"
    DUTCH_CIT = "dutch_cit"
    WITHHOLDING_TAX = "withholding_tax"
    VAT_INDIRECT_TAX = "vat_indirect_tax"
    TRANSFER_PRICING = "transfer_pricing"
    INTERNATIONAL_TAX = "international_tax"
    EU_TAX = "eu_tax"
    PILLAR_TWO = "pillar_two"
    EMPLOYMENT_TAX = "employment_tax"
    PRIVATE_CLIENT = "private_client"
    MA_TRANSACTION_TAX = "ma_transaction_tax"
    REAL_ESTATE_TAX = "real_estate_tax"
    CUSTOMS_EXCISE = "customs_excise"
    ENVIRONMENTAL_ENERGY_TAX = "environmental_energy_tax"
    TAX_INCENTIVES = "tax_incentives"
    TAX_ACCOUNTING = "tax_accounting"
    COMPLIANCE_FILING = "compliance_filing"
    CONTROVERSY = "controversy"
    GOVERNANCE_RISK = "governance_risk"
    SECTOR_TAX = "sector_tax"
    ENTITY_CLASSIFICATION = "entity_classification"
    # Legacy non-tax values retained only for old metadata compatibility.
    TRADE = "trade"
    ESG = "esg"
    PMO = "pmo"
    GENERAL = "general"


class DocumentUploadResponse(BaseModel):
    """Response after document upload"""
    document_id: str
    filename: str
    file_size: int
    status: DocumentStatus
    message: str


class DocumentEvaluation(BaseModel):
    """Brain's evaluation of uploaded document"""
    summary: str = Field(..., description="Concise summary of document content")
    key_insights: List[str] = Field(..., description="List of key insights extracted")
    detected_domains: List[Domain] = Field(..., description="Automatically detected domains")
    confidence_score: float = Field(..., ge=0.0, le=1.0, description="Confidence in domain detection")
    chunk_count: int = Field(..., description="Number of chunks created")
    

class DocumentMetadata(BaseModel):
    """Complete document metadata"""
    document_id: str
    filename: str
    file_size: int
    file_type: str
    upload_date: datetime
    uploader_id: str
    status: DocumentStatus
    domains: List[Domain] = Field(default_factory=list)
    evaluation: Optional[DocumentEvaluation] = None
    confirmed_date: Optional[datetime] = None
    

class DocumentListResponse(BaseModel):
    """List of user's uploaded documents"""
    documents: List[DocumentMetadata]
    total: int


class DocumentConfirmRequest(BaseModel):
    """Request to confirm document and add to knowledge base"""
    document_id: str
    selected_domains: List[Domain] = Field(..., description="User-selected domains for this document")
    notes: Optional[str] = Field(None, description="Optional notes from user")


class DocumentDetailResponse(BaseModel):
    """Detailed document information including full text"""
    metadata: DocumentMetadata
    full_text: Optional[str] = None
    chunks_preview: Optional[List[str]] = Field(None, description="Preview of first few chunks")
