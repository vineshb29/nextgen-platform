# app/api/v1/chat_history.py
"""
Chat History API - Stores Company Brain chat conversations in Azure Cosmos DB.
Each chat is tied to a Clerk userId for per-user isolation.
"""
from __future__ import annotations

import os
import uuid
from datetime import datetime, timezone
from functools import lru_cache
from typing import Any, Dict, List, Optional
from urllib.parse import urlparse

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field
from azure.cosmos import CosmosClient
from azure.cosmos.exceptions import CosmosHttpResponseError, CosmosResourceNotFoundError

from app.core.config import settings

router = APIRouter(prefix="/chats", tags=["Chat History"])


# ============================================================================
# Pydantic Models
# ============================================================================

class MessageBase(BaseModel):
    role: str = Field(..., description="user or assistant")
    content: str
    category: Optional[str] = None
    research_sources: List[Dict[str, Any]] = Field(default_factory=list)
    optimized_query: Optional[str] = None
    clarifying_questions: List[str] = Field(default_factory=list)


class MessageCreate(MessageBase):
    pass


class Message(MessageBase):
    id: str
    createdAt: str


class ChatCreate(BaseModel):
    userId: str = Field(..., description="Clerk user ID")
    firstMessage: str = Field(..., description="Initial user message to generate title")


class ChatUpdate(BaseModel):
    title: Optional[str] = None
    message: Optional[MessageCreate] = None


class Chat(BaseModel):
    id: str
    userId: str
    title: str
    createdAt: str
    updatedAt: str
    messages: List[Message] = Field(default_factory=list)


class ChatSummary(BaseModel):
    id: str
    title: str
    updatedAt: str


# ============================================================================
# Cosmos DB Helper
# ============================================================================

def _ensure_cosmos_bypasses_dead_proxy() -> None:
    endpoint = str(getattr(settings, "AZURE_COSMOS_ENDPOINT", "") or "").strip()
    if not endpoint:
        return

    host = (urlparse(endpoint).hostname or "").strip().lower()
    if not host:
        return

    no_proxy_parts = [part.strip() for part in str(os.environ.get("NO_PROXY", "") or "").split(",") if part.strip()]
    required_hosts = {host, ".documents.azure.com", "documents.azure.com"}
    changed = False
    for required in required_hosts:
        if required not in no_proxy_parts:
            no_proxy_parts.append(required)
            changed = True

    if changed:
        joined = ",".join(no_proxy_parts)
        os.environ["NO_PROXY"] = joined
        os.environ["no_proxy"] = joined


@lru_cache(maxsize=1)
def _get_cosmos_client() -> CosmosClient:
    _ensure_cosmos_bypasses_dead_proxy()
    return CosmosClient(
        str(settings.AZURE_COSMOS_ENDPOINT),
        credential=settings.AZURE_COSMOS_KEY,
        timeout=10,
        connection_timeout=3,
        retry_total=1,
        retry_connect=1,
        retry_read=1,
        retry_status=1,
        retry_backoff_max=2,
    )


def _get_container():
    """Get the Cosmos DB container for chats."""
    if not settings.AZURE_COSMOS_ENDPOINT or not settings.AZURE_COSMOS_KEY:
        raise HTTPException(status_code=503, detail="Cosmos DB not configured")

    try:
        client = _get_cosmos_client()
        database = client.get_database_client(settings.AZURE_COSMOS_DATABASE_NAME)
        return database.get_container_client(settings.AZURE_COSMOS_CHAT_CONTAINER)
    except Exception as exc:
        raise HTTPException(status_code=503, detail=f"Chat storage unavailable: {exc}")


def _generate_chat_title(text: str) -> str:
    """Generate a clean human-friendly chat title from the first message."""
    if not text:
        return "New Chat"
    
    # Remove common prefixes
    import re
    cleaned = re.sub(
        r'^(hi|hello|hey|please|can you|help|i need|we need)\s*',
        '',
        text,
        flags=re.IGNORECASE
    ).strip()
    
    # Collapse whitespace
    cleaned = re.sub(r'\s+', ' ', cleaned)
    
    # Truncate
    if len(cleaned) > 40:
        return cleaned[:40] + "..."
    
    return cleaned or "New Chat"


def _now_iso() -> str:
    """Return current UTC time as ISO string."""
    return datetime.now(timezone.utc).isoformat()


# ============================================================================
# API Endpoints
# ============================================================================

@router.post("", response_model=Chat, status_code=201)
async def create_chat(payload: ChatCreate):
    """Create a new chat with an initial user message."""
    container = _get_container()
    
    now = _now_iso()
    chat_id = str(uuid.uuid4())
    message_id = str(uuid.uuid4())
    
    chat_doc = {
        "id": chat_id,
        "type": "chat",
        "userId": payload.userId,
        "title": _generate_chat_title(payload.firstMessage),
        "createdAt": now,
        "updatedAt": now,
        "messages": [
            {
                "id": message_id,
                "role": "user",
                "content": payload.firstMessage,
                "createdAt": now,
                "category": None,
                "research_sources": [],
                "optimized_query": None,
                "clarifying_questions": [],
            }
        ],
    }
    
    container.upsert_item(chat_doc)
    return chat_doc


@router.get("", response_model=List[ChatSummary])
async def list_chats(userId: str = Query(..., description="Clerk user ID")):
    """List all chats for a user, ordered by most recent first."""
    container = _get_container()

    query = (
        "SELECT c.id, c.title, c.updatedAt FROM c "
        "WHERE c.userId = @userId AND (NOT IS_DEFINED(c.type) OR c.type = 'chat') "
        "ORDER BY c.updatedAt DESC"
    )
    try:
        items = list(container.query_items(
            query=query,
            parameters=[{"name": "@userId", "value": userId}],
            enable_cross_partition_query=False,
            partition_key=userId
        ))
        return items
    except CosmosHttpResponseError as exc:
        raise HTTPException(status_code=503, detail=f"Chat history query failed: {exc}")


@router.get("/{chat_id}", response_model=Chat)
async def get_chat(chat_id: str, userId: str = Query(..., description="Clerk user ID")):
    """Get a single chat with all messages."""
    container = _get_container()

    try:
        item = container.read_item(item=chat_id, partition_key=userId)
        return item
    except CosmosResourceNotFoundError:
        raise HTTPException(status_code=404, detail="Chat not found")
    except CosmosHttpResponseError as exc:
        raise HTTPException(status_code=503, detail=f"Chat history read failed: {exc}")


@router.patch("/{chat_id}", response_model=Chat)
async def update_chat(
    chat_id: str,
    payload: ChatUpdate,
    userId: str = Query(..., description="Clerk user ID")
):
    """Update a chat: rename and/or add a message."""
    container = _get_container()
    
    try:
        item = container.read_item(item=chat_id, partition_key=userId)
    except CosmosResourceNotFoundError:
        raise HTTPException(status_code=404, detail="Chat not found")
    except CosmosHttpResponseError as exc:
        raise HTTPException(status_code=503, detail=f"Chat history read failed: {exc}")
    
    now = _now_iso()
    
    if payload.title is not None:
        item["title"] = payload.title
    
    if payload.message is not None:
        new_msg = {
            "id": str(uuid.uuid4()),
            "role": payload.message.role,
            "content": payload.message.content,
            "createdAt": now,
            "category": payload.message.category,
            "research_sources": payload.message.research_sources,
            "optimized_query": payload.message.optimized_query,
            "clarifying_questions": payload.message.clarifying_questions,
        }
        item["messages"].append(new_msg)
    
    item["updatedAt"] = now
    try:
        container.upsert_item(item)
        return item
    except CosmosHttpResponseError as exc:
        raise HTTPException(status_code=503, detail=f"Chat history update failed: {exc}")


@router.delete("/{chat_id}", status_code=204)
async def delete_chat(chat_id: str, userId: str = Query(..., description="Clerk user ID")):
    """Delete a single chat."""
    container = _get_container()
    
    try:
        container.delete_item(item=chat_id, partition_key=userId)
    except CosmosResourceNotFoundError:
        raise HTTPException(status_code=404, detail="Chat not found")
    except CosmosHttpResponseError as exc:
        raise HTTPException(status_code=503, detail=f"Chat history delete failed: {exc}")


@router.delete("", status_code=204)
async def clear_all_chats(userId: str = Query(..., description="Clerk user ID")):
    """Delete all chats for a user."""
    container = _get_container()
    
    query = "SELECT c.id FROM c WHERE c.userId = @userId AND (NOT IS_DEFINED(c.type) OR c.type = 'chat')"
    try:
        items = list(container.query_items(
            query=query,
            parameters=[{"name": "@userId", "value": userId}],
            enable_cross_partition_query=False,
            partition_key=userId
        ))
    except CosmosHttpResponseError as exc:
        raise HTTPException(status_code=503, detail=f"Chat history query failed: {exc}")

    for item in items:
        try:
            container.delete_item(item=item["id"], partition_key=userId)
        except CosmosResourceNotFoundError:
            pass  # Already deleted
        except CosmosHttpResponseError as exc:
            raise HTTPException(status_code=503, detail=f"Chat history delete failed: {exc}")
