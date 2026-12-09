"""Send Python files to the separate Code Robot API."""

import httpx
import os

from pydantic import BaseModel, ConfigDict, Field

API_BASE_URL = os.getenv("CODE_ROBOT_API_BASE_URL", "http://127.0.0.1:8000")
REQUEST_TIMEOUT_SECONDS = 10.0
MAX_UPLOAD_BYTES = 1_000_000


class CheckerError(Exception):
    """Report a request that could not produce a syntax result."""


class SyntaxCheckResponse(BaseModel):
    """Validate the result returned by the syntax checker."""

    model_config = ConfigDict(strict=True, extra="forbid")

    is_valid: bool
    message: str = Field(min_length=1)
    line: int | None = Field(ge=1)


def _error_message(response: httpx.Response) -> str:
    """Extract expected file errors and provide a readable fallback."""
    if response.status_code == 413:
        fallback = "The file is too large. Please select a smaller file."
    elif response.status_code == 422:
        fallback = "Select one Python (.py) file and try again."
    else:
        fallback = "The checker could not complete the request. Please try again."

    if response.status_code not in {400, 413}:
        return fallback

    try:
        payload = response.json()
    except ValueError:
        return fallback

    if isinstance(payload, dict):
        detail = payload.get("detail")
        if isinstance(detail, str) and detail.strip():
            return detail

    return fallback


async def check_python_file(
    filename: str,
    content: bytes,
) -> SyntaxCheckResponse:
    """Upload file bytes for checking without executing or saving them."""
    try:
        async with httpx.AsyncClient(
            base_url=API_BASE_URL,
            timeout=REQUEST_TIMEOUT_SECONDS,
            trust_env=False,
        ) as client:
            response = await client.post(
                "/check-file",
                files={"file": (filename, content, "text/x-python")},
            )
    except httpx.TimeoutException as error:
        raise CheckerError(
            "The check timed out. Please try again."
        ) from error
    except httpx.RequestError as error:
        raise CheckerError(
            "The checker is currently unavailable. Please try again shortly."
        ) from error

    if response.status_code != 200:
        raise CheckerError(_error_message(response))

    try:
        return SyntaxCheckResponse.model_validate(response.json())
    except ValueError as error:
        raise CheckerError(
            "The checker returned an unexpected response. Please try again."
        ) from error