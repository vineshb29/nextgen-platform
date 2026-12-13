from typing import Any, Dict, List, Optional, Literal
from pydantic import BaseModel, Field

class ChatMessage(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(default="")

class ChatRequest(BaseModel):
    message: str = Field(..., min_length=1)
    history: List[ChatMessage] = Field(default_factory=list)
    attachments: List[str] = Field(default_factory=list)
    domain: Optional[str] = None
    persona: Optional[str] = None
    route_meta: Optional[Dict[str, Any]] = None
    override: Optional[str] = None
    web_search_enabled: bool = Field(default=False, description="Enable web search")
    deep_research_enabled: bool = Field(default=False, description="Enable deep research")
    client_context_enabled: bool = Field(
        default=False,
        description="Force inclusion of local client KB context",
    )
    model: Optional[str] = Field(default=None, description="Model deployment to use (e.g., gpt-5.2, gpt-5-pro)")


class ChatResponse(BaseModel):
    answer: str
    domain: str
    route: Dict[str, Any]
    history: List[ChatMessage]
    combined_prompt: str
    attachments_text: str
    research_context: Optional[str] = Field(default=None, description="Research results context")
    research_sources: Optional[List[Dict[str, str]]] = Field(default=None, description="Research sources")
    optimized_query: Optional[str] = Field(default=None, description="Optimized research query used")
    clarifying_questions: Optional[List[str]] = Field(default=None, description="Questions to refine research")

