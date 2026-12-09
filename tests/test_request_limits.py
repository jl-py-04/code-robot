"""Test early request limits before source validation."""

import json
from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient

from limits import MAX_JSON_REQUEST_BYTES, MAX_SOURCE_CHARACTERS
from main import app


@pytest.fixture
def client() -> Iterator[TestClient]:
    with TestClient(app) as test_client:
        yield test_client


def test_check_accepts_body_at_byte_limit(client: TestClient) -> None:
    body = b'{"source":"pass"}'
    body += b" " * (MAX_JSON_REQUEST_BYTES - len(body))

    response = client.post(
        "/check",
        content=body,
        headers={"Content-Type": "application/json"},
    )

    assert response.status_code == 200
    assert response.json()["is_valid"] is True


def test_check_rejects_body_above_byte_limit(client: TestClient) -> None:
    body = b'{"source":"pass"}'
    body += b" " * (MAX_JSON_REQUEST_BYTES + 1 - len(body))

    response = client.post(
        "/check",
        content=body,
        headers={"Content-Type": "application/json"},
    )

    assert response.status_code == 413


def test_check_limits_body_without_content_length(
    client: TestClient,
) -> None:
    def chunks() -> Iterator[bytes]:
        yield b'{"source":"pass"}'
        yield b" " * MAX_JSON_REQUEST_BYTES

    response = client.post(
        "/check",
        content=chunks(),
        headers={"Content-Type": "application/json"},
    )

    assert "content-length" not in response.request.headers
    assert response.status_code == 413


def test_check_does_not_trust_a_small_content_length(
    client: TestClient,
) -> None:
    response = client.post(
        "/check",
        content=b" " * (MAX_JSON_REQUEST_BYTES + 1),
        headers={
            "Content-Type": "application/json",
            "Content-Length": "1",
        },
    )

    assert response.status_code == 413


def test_check_accepts_escaped_unicode_at_character_limit(
    client: TestClient,
) -> None:
    source = "#" + "\U0001f916" * (MAX_SOURCE_CHARACTERS - 1)
    body = json.dumps(
        {"source": source},
        ensure_ascii=True,
    ).encode("ascii")

    response = client.post(
        "/check",
        content=body,
        headers={"Content-Type": "application/json"},
    )

    assert response.status_code == 200
    assert response.json()["is_valid"] is True