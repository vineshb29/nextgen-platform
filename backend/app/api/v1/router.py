# backend/app/api/router.py

from fastapi import APIRouter

from app.api.v1 import (
    health,
)

api_router = APIRouter()

# Core routes
api_router.include_router(health.router, prefix="/health", tags=["health"])
