from fastapi import APIRouter
from app.schemas.pipeline import PipelineRequest, PipelineResponse
from app.services.pipeline import run_pipeline

router = APIRouter()

@router.post("", response_model=PipelineResponse)
async def pipeline_route(payload: PipelineRequest) -> PipelineResponse:
    # Convert chat history to PromptFlow format
    chat_history = [turn.model_dump() for turn in payload.chat_history]
    
    answer = run_pipeline(
        query=payload.chat_input,
        files_context=payload.attachments_text or "",
        chat_history=chat_history,
        stream=False
    )
    return PipelineResponse(answer=answer)
