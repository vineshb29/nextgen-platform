# backend/app/schemas/knowledge_base.py
from sqlalchemy import Column, Integer, String, Text, DateTime
from sqlalchemy.sql import func
from app.core.database import Base
from pydantic import BaseModel
from typing import Optional
from datetime import datetime


# SQLAlchemy Model
class KnowledgeBase(Base):
    __tablename__ = "knowledge_base"

    id = Column(Integer, primary_key=True, index=True)
    title = Column(String, index=True)
    content = Column(Text)
    file_path = Column(String)
    file_type = Column(String, nullable=True)
    category = Column(String, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())


# Pydantic Schemas for API
class KnowledgeBaseResponse(BaseModel):
    id: int
    title: str
    content: str
    file_path: str
    file_type: Optional[str] = None
    category: Optional[str] = None
    created_at: Optional[datetime] = None
    
    class Config:
        from_attributes = True


class KnowledgeBaseSearch(BaseModel):
    query: Optional[str] = None
    category: Optional[str] = None
    file_type: Optional[str] = None
