# app/core/cors.py
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

def configure_cors(app: FastAPI, allowed_origins: list[str]) -> None:
    allow_all = any(origin.strip() == "*" for origin in allowed_origins or [])
    # Keep explicit origin lists, but also allow local dev ports (3000, 3001, 3002, ...)
    # so frontend restarts on a different port do not fail with "Failed to fetch".
    local_dev_origin_regex = r"^https?://(localhost|127\.0\.0\.1)(:\d+)?$"
    allow_origin_regex = ".*" if allow_all else local_dev_origin_regex
    if allow_all:
        allowed_origins = []
    app.add_middleware(
        CORSMiddleware,
        allow_origins=allowed_origins,
        allow_origin_regex=allow_origin_regex,
        allow_credentials=not allow_all,
        allow_methods=["*"],
        allow_headers=["*"],
        expose_headers=["content-disposition"],
    )
