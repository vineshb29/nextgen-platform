from fastapi import APIRouter
from app.schemas.classify import ClassifyRequest, ClassifyResponse
from app.router.classify import classify as run_classify  # your existing helper

router = APIRouter()

@router.post("", response_model=ClassifyResponse)
async def classify_route(payload: ClassifyRequest) -> ClassifyResponse:
    result = run_classify(payload.question)
    return ClassifyResponse(**result)
