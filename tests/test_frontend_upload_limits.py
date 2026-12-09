"""Test request limits around a mounted upload service."""

from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient
from starlette.applications import Starlette
from starlette.datastructures import UploadFile
from starlette.requests import Request
from starlette.responses import JSONResponse
from starlette.routing import Route, WebSocketRoute
from starlette.websockets import WebSocket

from code_robot_ui.api_client import MAX_UPLOAD_BYTES
from code_robot_ui.upload_limits import (
    MAX_UPLOAD_REQUEST_BYTES,
    create_upload_api,
)


@pytest.fixture
def client() -> Iterator[TestClient]:
    async def upload(request: Request) -> JSONResponse:
        async with request.form() as form:
            file = form["file"]
            assert isinstance(file, UploadFile)
            content = await file.read()
            return JSONResponse({"size": len(content)})

    async def websocket_endpoint(websocket: WebSocket) -> None:
        await websocket.accept()
        await websocket.send_text("connected")
        await websocket.close()

    upload_service = Starlette(
        routes=[
            Route("/_upload", upload, methods=["POST"]),
            WebSocketRoute("/_event", websocket_endpoint),
        ]
    )
    app = create_upload_api()
    app.mount("", upload_service)

    with TestClient(app) as test_client:
        yield test_client


@pytest.mark.parametrize("size", [0, 10, MAX_UPLOAD_BYTES])
def test_upload_accepts_allowed_file_sizes(
    client: TestClient,
    size: int,
) -> None:
    response = client.post(
        "/_upload",
        files={"file": ("example.py", b"#" * size)},
    )

    assert response.status_code == 200
    assert response.json()["size"] == size


def test_upload_rejects_oversized_request(client: TestClient) -> None:
    response = client.post(
        "/_upload",
        files={"file": ("example.py", b"#" * MAX_UPLOAD_REQUEST_BYTES)},
    )

    assert response.status_code == 413


def test_upload_limits_request_without_content_length(
    client: TestClient,
) -> None:
    def chunks() -> Iterator[bytes]:
        yield (
            b"--robot\r\n"
            b'Content-Disposition: form-data; name="file"; '
            b'filename="example.py"\r\n\r\n'
        )
        yield b"#" * MAX_UPLOAD_REQUEST_BYTES
        yield b"\r\n--robot--\r\n"

    response = client.post(
        "/_upload",
        content=chunks(),
        headers={"Content-Type": "multipart/form-data; boundary=robot"},
    )

    assert "content-length" not in response.request.headers
    assert response.status_code == 413


def test_request_limit_preserves_websocket_connections(
    client: TestClient,
) -> None:
    with client.websocket_connect("/_event") as websocket:
        assert websocket.receive_text() == "connected"