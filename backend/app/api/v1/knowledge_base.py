# backend/app/api/v1/knowledge_base.py
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from typing import List, Optional
from app.core.database import get_db
from app.schemas.knowledge_base import KnowledgeBase, KnowledgeBaseResponse

router = APIRouter()


@router.get("/search", response_model=List[KnowledgeBaseResponse])
def search_knowledge_base(
    query: Optional[str] = Query(None, description="Search query"),
    category: Optional[str] = Query(None, description="Filter by category"),
    file_type: Optional[str] = Query(None, description="Filter by file type"),
    limit: int = Query(10, ge=1, le=100, description="Maximum results"),
    db: Session = Depends(get_db)
):
    """
    Search knowledge base by query with optional filters.
    """
    kb_query = db.query(KnowledgeBase)
    
    # Apply filters
    if category:
        kb_query = kb_query.filter(KnowledgeBase.category == category)
    
    if file_type:
        kb_query = kb_query.filter(KnowledgeBase.file_type == file_type)
    
    if query:
        search_filter = (
            KnowledgeBase.content.contains(query) | 
            KnowledgeBase.title.contains(query)
        )
        kb_query = kb_query.filter(search_filter)
    
    results = kb_query.limit(limit).all()
    return results


@router.get("/categories", response_model=List[str])
def get_categories(db: Session = Depends(get_db)):
    """
    Get all unique categories in the knowledge base.
    """
    categories = db.query(KnowledgeBase.category).distinct().all()
    return [cat[0] for cat in categories if cat[0]]


@router.get("/types", response_model=List[str])
def get_file_types(db: Session = Depends(get_db)):
    """
    Get all file types in knowledge base.
    """
    types = db.query(KnowledgeBase.file_type).distinct().all()
    return [t[0] for t in types if t[0]]


@router.get("/all", response_model=List[KnowledgeBaseResponse])
def get_all_knowledge_base(
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=1000),
    db: Session = Depends(get_db)
):
    """
    Get all knowledge base entries with pagination.
    """
    items = db.query(KnowledgeBase).offset(skip).limit(limit).all()
    return items


@router.get("/{kb_id}", response_model=KnowledgeBaseResponse)
def get_knowledge_base_item(kb_id: int, db: Session = Depends(get_db)):
    """
    Get specific knowledge base item by ID.
    """
    kb_item = db.query(KnowledgeBase).filter(KnowledgeBase.id == kb_id).first()
    if not kb_item:
        raise HTTPException(status_code=404, detail="Knowledge base item not found")
    return kb_item


@router.get("/stats/summary")
def get_knowledge_base_stats(db: Session = Depends(get_db)):
    """
    Get statistics about the knowledge base.
    """
    total_items = db.query(KnowledgeBase).count()
    categories = db.query(KnowledgeBase.category).distinct().count()
    file_types = db.query(KnowledgeBase.file_type).distinct().count()
    
    return {
        "total_items": total_items,
        "unique_categories": categories,
        "unique_file_types": file_types
    }
