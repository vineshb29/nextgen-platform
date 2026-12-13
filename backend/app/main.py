# backend/app/main.py
from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from fastapi import FastAPI

from app.api.router import api_router
from app.core.cors import configure_cors
from app.core.config import settings  # keep using your existing core/config

# Configure logging to show INFO level messages
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    # warmups / teardown if needed
    yield

def create_app() -> FastAPI:
    app = FastAPI(title="Company TaxVelocity Backend", version="1.0.0", lifespan=lifespan)

    @app.get("/")
    async def root():
        return {"status": "online", "message": "Company TaxVelocity API is running"}
    configure_cors(app, settings.allowed_origins_list if hasattr(settings, "allowed_origins_list") else ["*"])

    @app.get("/")
    async def root() -> dict[str, str]:
        return {"status": "ok", "service": "taxvelocity-backend"}

    # Mount API under both /api and root to avoid prefix mismatches during local/dev runs
    app.include_router(api_router, prefix="/api")
    # Mount isolated product routers
    from app.api.router import tax_velocity_router
    app.include_router(tax_velocity_router, prefix="/api/tax-velocity")

    return app

app = create_app()
