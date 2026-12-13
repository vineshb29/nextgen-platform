from __future__ import annotations

import hashlib
from typing import Any, Dict, Optional

import httpx
from fastapi import APIRouter, Header, HTTPException, Request, Response
from pydantic import BaseModel, Field

from app.core.config import settings
from app.tax_velocity.services.taxjarvis_service import (
    build_realtime_session_payload,
    create_realtime_client_secret,
    exchange_sdp_offer,
    realtime_calls_url,
    realtime_client_secrets_url,
    realtime_legacy_target_uri,
    run_taxjarvis_tool,
)

router = APIRouter()


class TaxJarvisSessionRequest(BaseModel):
    voice: Optional[str] = None
    user_context: str = ""
    safety_identifier: Optional[str] = None


class TaxJarvisToolRequest(BaseModel):
    name: str = Field(..., min_length=1)
    arguments: Dict[str, Any] | str | None = None


def _stable_safety_identifier(value: Optional[str]) -> Optional[str]:
    if not value:
        return None
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


@router.get("/config")
async def taxjarvis_config() -> Dict[str, Any]:
    return {
        "deployment": settings.TAXJARVIS_REALTIME_DEPLOYMENT,
        "voice": settings.TAXJARVIS_REALTIME_VOICE or "verse",
        "client_secrets_url": realtime_client_secrets_url(),
        "calls_url": realtime_calls_url(),
        "legacy_target_uri": realtime_legacy_target_uri(),
        "tools": ["retrieve_tax_authorities"],
        "configured": bool(
            settings.TAXJARVIS_REALTIME_API_KEY
            or settings.AZURE_VOICELIVE_API_KEY
            or settings.AZURE_OPENAI_API_KEY
        ),
    }


@router.post("/session")
async def create_taxjarvis_session(payload: TaxJarvisSessionRequest) -> Dict[str, Any]:
    try:
        return await create_realtime_client_secret(
            voice=payload.voice,
            user_context=payload.user_context,
            safety_identifier=_stable_safety_identifier(payload.safety_identifier),
        )
    except httpx.HTTPStatusError as exc:
        detail = exc.response.text[:1000] if exc.response is not None else str(exc)
        raise HTTPException(status_code=502, detail=f"Realtime session creation failed: {detail}") from exc
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=500, detail=f"Realtime session creation failed: {type(exc).__name__}") from exc


@router.post("/session-payload")
async def taxjarvis_session_payload(payload: TaxJarvisSessionRequest) -> Dict[str, Any]:
    return build_realtime_session_payload(voice=payload.voice, user_context=payload.user_context)


@router.post("/webrtc/sdp")
async def taxjarvis_webrtc_sdp(
    request: Request,
    x_taxjarvis_voice: Optional[str] = Header(default=None),
    x_taxjarvis_context: Optional[str] = Header(default=None),
    x_taxjarvis_safety_identifier: Optional[str] = Header(default=None),
) -> Response:
    sdp_offer = (await request.body()).decode("utf-8", errors="ignore").strip()
    if not sdp_offer:
        raise HTTPException(status_code=400, detail="SDP offer body is required.")
    try:
        sdp_answer, headers = await exchange_sdp_offer(
            sdp_offer,
            voice=x_taxjarvis_voice,
            user_context=x_taxjarvis_context or "",
            safety_identifier=_stable_safety_identifier(x_taxjarvis_safety_identifier),
        )
    except httpx.HTTPStatusError as exc:
        detail = exc.response.text[:1000] if exc.response is not None else str(exc)
        raise HTTPException(status_code=502, detail=f"Realtime SDP exchange failed: {detail}") from exc
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=500, detail=f"Realtime SDP exchange failed: {type(exc).__name__}") from exc

    return Response(content=sdp_answer, media_type="application/sdp", headers=headers)


@router.post("/tools/run")
async def taxjarvis_run_tool(payload: TaxJarvisToolRequest) -> Dict[str, Any]:
    try:
        return run_taxjarvis_tool(payload.name, payload.arguments)
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=500, detail=f"TaxJarvis tool failed: {type(exc).__name__}") from exc


@router.post("/tools/retrieve")
async def taxjarvis_retrieve(payload: Dict[str, Any]) -> Dict[str, Any]:
    return run_taxjarvis_tool("retrieve_tax_authorities", payload)
