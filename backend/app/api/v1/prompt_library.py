"""Prompt Library API backed by Cosmos DB.

Saved prompts are partitioned by Clerk userId. They are stored in the existing
Cosmos chat container with type='prompt' to avoid requiring a new production
container.
"""
from __future__ import annotations

import uuid
from typing import List, Literal

from azure.cosmos.exceptions import CosmosHttpResponseError, CosmosResourceNotFoundError
from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field

from app.api.v1.chat_history import _get_container, _now_iso

router = APIRouter(prefix="/prompts", tags=["Prompt Library"])

PromptCategory = Literal["COMPLIANCE", "TAX PLANNING", "REPORTING", "CORPORATE TAX", "ADVISORY"]


class PromptBuilderState(BaseModel):
    scenarioName: str = ""
    objective: str = ""
    taxArea: str = ""
    jurisdiction: str = ""
    deliverable: str = ""
    tone: str = ""
    facts: str = ""
    constraints: str = ""
    outputFormat: str = ""


class PromptCreate(BaseModel):
    userId: str = Field(..., description="Clerk user ID")
    title: str = Field(..., min_length=1, max_length=120)
    description: str = Field(default="", max_length=300)
    category: PromptCategory = "ADVISORY"
    tags: List[str] = Field(default_factory=list)
    prompt: str = Field(..., min_length=1)
    builderState: PromptBuilderState = Field(default_factory=PromptBuilderState)


class PromptItem(PromptCreate):
    id: str
    type: Literal["prompt"] = "prompt"
    source: Literal["builder"] = "builder"
    createdAt: str
    updatedAt: str


def _clean_tags(tags: List[str]) -> List[str]:
    seen: set[str] = set()
    cleaned: List[str] = []
    for tag in tags:
        value = str(tag).strip().lower()
        if not value or value in seen:
            continue
        seen.add(value)
        cleaned.append(value[:40])
    return cleaned[:8]


@router.get("", response_model=List[PromptItem])
async def list_prompts(userId: str = Query(..., description="Clerk user ID")):
    container = _get_container()
    query = "SELECT * FROM c WHERE c.userId = @userId AND c.type = 'prompt' ORDER BY c.updatedAt DESC"
    try:
        return list(
            container.query_items(
                query=query,
                parameters=[{"name": "@userId", "value": userId}],
                enable_cross_partition_query=False,
                partition_key=userId,
            )
        )
    except CosmosHttpResponseError as exc:
        raise HTTPException(status_code=503, detail=f"Prompt library query failed: {exc}")


@router.post("", response_model=PromptItem, status_code=201)
async def create_prompt(payload: PromptCreate):
    container = _get_container()
    now = _now_iso()
    prompt_doc = {
        "id": str(uuid.uuid4()),
        "type": "prompt",
        "source": "builder",
        "userId": payload.userId,
        "title": payload.title.strip(),
        "description": payload.description.strip(),
        "category": payload.category,
        "tags": _clean_tags(payload.tags),
        "prompt": payload.prompt.strip(),
        "builderState": payload.builderState.model_dump(),
        "createdAt": now,
        "updatedAt": now,
    }
    try:
        container.upsert_item(prompt_doc)
        return prompt_doc
    except CosmosHttpResponseError as exc:
        raise HTTPException(status_code=503, detail=f"Prompt library save failed: {exc}")


@router.delete("/{prompt_id}", status_code=204)
async def delete_prompt(prompt_id: str, userId: str = Query(..., description="Clerk user ID")):
    container = _get_container()
    try:
        item = container.read_item(item=prompt_id, partition_key=userId)
        if item.get("type") != "prompt":
            raise HTTPException(status_code=404, detail="Prompt not found")
        container.delete_item(item=prompt_id, partition_key=userId)
    except CosmosResourceNotFoundError:
        raise HTTPException(status_code=404, detail="Prompt not found")
    except CosmosHttpResponseError as exc:
        raise HTTPException(status_code=503, detail=f"Prompt library delete failed: {exc}")
