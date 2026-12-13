"""
Model selection and testing endpoints
"""
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from typing import List, Dict, Optional
import logging

from app.core.config import Settings
from app.core.llm_client import chat

logger = logging.getLogger(__name__)
settings = Settings()
router = APIRouter()


class ModelInfo(BaseModel):
    """Model information"""
    name: str
    display_name: str
    is_default: bool


class ModelTestRequest(BaseModel):
    """Request to test a specific model"""
    model_name: str
    test_message: Optional[str] = "Hello, this is a test message."


class ModelTestResponse(BaseModel):
    """Response from model test"""
    model_name: str
    success: bool
    response: Optional[str] = None
    error: Optional[str] = None
    latency_ms: Optional[float] = None


@router.get("/available", response_model=List[ModelInfo])
async def get_available_models():
    """
    Get list of available models
    
    Returns:
        List of available model deployments with display names
    """
    try:
        models = []
        
        # Base model (always available) - now gpt-5.2
        models.append(ModelInfo(
            name=settings.BASE_MODEL,
            display_name="GPT-5.2 (Default)",
            is_default=True
        ))
        
        # Model 2 (if configured) - optional alternate deployment
        if settings.MODEL_2:
            models.append(ModelInfo(
                name=settings.MODEL_2,
                display_name="GPT-5.2 (Alt)",
                is_default=False
            ))
        
        # Model 3 (if configured)
        if settings.MODEL_3:
            models.append(ModelInfo(
                name=settings.MODEL_3,
                display_name="GPT-5 Pro",
                is_default=False
            ))
        
        return models
    
    except Exception as e:
        logger.error(f"Error fetching available models: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/test", response_model=ModelTestResponse)
async def test_model(request: ModelTestRequest):
    """
    Test connection to a specific model
    
    Args:
        request: Model test request with model name and optional test message
        
    Returns:
        Test results including response, latency, and any errors
    """
    import time
    
    try:
        # Validate model exists in available models
        available = settings.available_models
        if request.model_name not in available:
            raise HTTPException(
                status_code=400,
                detail=f"Model '{request.model_name}' not found. Available: {available}"
            )
        
        # Record start time
        start_time = time.time()
        
        # Test the model with a simple completion
        try:
            response_text = chat(
                system="You are a helpful assistant. Respond briefly.",
                user=request.test_message,
                model=request.model_name,
                temperature=0.7,
                max_tokens=100
            )
            
            # Calculate latency
            latency_ms = (time.time() - start_time) * 1000
            
            return ModelTestResponse(
                model_name=request.model_name,
                success=True,
                response=response_text,
                latency_ms=round(latency_ms, 2)
            )
            
        except Exception as model_error:
            logger.error(f"Model test failed for {request.model_name}: {model_error}")
            return ModelTestResponse(
                model_name=request.model_name,
                success=False,
                error=str(model_error)
            )
    
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error testing model: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/test-all", response_model=List[ModelTestResponse])
async def test_all_models():
    """
    Test connection to all available models
    
    Returns:
        List of test results for all models
    """
    try:
        available = settings.available_models
        results = []
        
        for model_name in available:
            result = await test_model(ModelTestRequest(model_name=model_name))
            results.append(result)
        
        return results
    
    except Exception as e:
        logger.error(f"Error testing all models: {e}")
        raise HTTPException(status_code=500, detail=str(e))


