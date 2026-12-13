from typing import List, Optional
from pydantic import BaseModel, Field
from app.schemas.common import ChatTurn

class PipelineRequest(BaseModel):
    domain: str = Field(default="General", description="Target assistant domain label")
    chat_input: str = Field(..., min_length=1)
    chat_history: List[ChatTurn] = Field(default_factory=list)
    combined_prompt: Optional[str] = None
    attachments_text: str = ""
    persona: Optional[str] = None

class PipelineResponse(BaseModel):
    answer: str
