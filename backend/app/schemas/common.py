from typing import Any, Dict
from pydantic import BaseModel, Field

class ChatTurn(BaseModel):
    inputs: Dict[str, Any] = Field(default_factory=dict)
    outputs: Dict[str, Any] = Field(default_factory=dict)
