from __future__ import annotations

import os
from pathlib import Path
from typing import Dict, IO

from fastapi import APIRouter, File, HTTPException, UploadFile
from fastapi.responses import FileResponse
from starlette.background import BackgroundTask

from app.services.transfer_pricing import TransferPricingValidationError, generate_transfer_pricing
from app.utils.uploads import persist_upload

router = APIRouter()


@router.post("/fill")
async def transfer_pricing_fill(
    guidelines: UploadFile | None = File(default=None),
    transcript: UploadFile | None = File(default=None),
    pdf: UploadFile | None = File(default=None),
    excel: UploadFile | None = File(default=None),
    template: UploadFile | None = File(default=None),
) -> FileResponse:
    """
    Accepts the Transfer Pricing tool inputs (guidelines, transcript, pdf, excel, template)
    and returns a filled DOCX/PPTX.
    """
    uploads: Dict[str, IO[bytes]] = {}
    temp_paths: list[str] = []
    handles: list[IO[bytes]] = []
    template_name: str | None = template.filename if template else None

    async def _store(name: str, upload: UploadFile | None) -> None:
        nonlocal template_name
        if not upload:
            return
        handle, path, original = await persist_upload(upload)
        uploads[name] = handle
        temp_paths.append(path)
        handles.append(handle)
        if name == "template" and original:
            template_name = original

    try:
        await _store("guidelines", guidelines)
        await _store("transcript", transcript)
        await _store("pdf", pdf)
        await _store("excel", excel)
        await _store("template", template)

        if not uploads:
            raise HTTPException(status_code=400, detail="No files were provided.")

        try:
            output_path = generate_transfer_pricing(uploads)
        except TransferPricingValidationError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
    finally:
        for handle in handles:
            try:
                handle.close()
            except Exception:
                pass
        for path in temp_paths:
            try:
                os.unlink(path)
            except Exception:
                pass

    if not output_path or not os.path.exists(output_path):
        raise HTTPException(status_code=500, detail="Transfer pricing generation failed.")

    suffix = Path(output_path).suffix.lower()
    if suffix == ".pptx":
        media_type = "application/vnd.openxmlformats-officedocument.presentationml.presentation"
    elif suffix == ".docx":
        media_type = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
    else:
        media_type = "application/octet-stream"

    download_stem = Path((template_name or "transfer-pricing-output")).stem or "transfer-pricing-output"
    download_name = f"{download_stem}-filled{suffix or '.docx'}"

    background = BackgroundTask(lambda: os.unlink(output_path))
    return FileResponse(path=output_path, filename=download_name, media_type=media_type, background=background)
