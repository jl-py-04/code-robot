"""Limit request bodies before Reflex processes uploaded files."""

from fastapi import FastAPI

from .api_client import MAX_UPLOAD_BYTES

MAX_UPLOAD_REQUEST_BYTES = MAX_UPLOAD_BYTES + 16_384


def create_upload_api() -> FastAPI:
    """Create the request limit around Reflex's internal service."""
    return FastAPI(
        max_body_size=MAX_UPLOAD_REQUEST_BYTES,
        docs_url=None,
        redoc_url=None,
        openapi_url=None,
    )