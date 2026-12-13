from pydantic import BaseModel, Field

class ClassifyRequest(BaseModel):
    question: str = Field(..., min_length=1)

class ClassifyResponse(BaseModel):
    label: str
    confidence: float
    reason: str
