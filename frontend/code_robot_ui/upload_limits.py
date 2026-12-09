"""Limit request bodies before Reflex processes uploaded files."""

import os

from fastapi import FastAPI

from .api_client import MAX_UPLOAD_BYTES
from .production_limits import ProductionLimits

MAX_UPLOAD_REQUEST_BYTES = MAX_UPLOAD_BYTES + 16_384


def create_upload_api() -> FastAPI:
    """Create the request limit around Reflex's internal service."""
    api = FastAPI(
        max_body_size=MAX_UPLOAD_REQUEST_BYTES,
        docs_url=None,
        redoc_url=None,
        openapi_url=None,
    )

    if os.getenv("CODE_ROBOT_PRODUCTION_LIMITS") == "1":
        api.add_middleware(ProductionLimits)

    return api