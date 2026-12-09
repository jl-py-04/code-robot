"""Test API validation errors for malformed source values."""

import pytest
from fastapi.testclient import TestClient

from main import app


def test_check_rejects_invalid_unicode_without_server_error() -> None:
    with TestClient(app) as client:
        response = client.post(
            "/check",
            content=b'{"source":"\\ud800"}',
            headers={"Content-Type": "application/json"},
        )

    assert response.status_code == 422
    errors = response.json()["detail"]
    assert any(
        error["type"] == "string_unicode"
        and error["loc"] == ["body", "source"]
        for error in errors
    )


@pytest.mark.parametrize(
    "content",
    [
        b'{"source":NaN}',
        b'{"source":Infinity}',
        b'{"source":1e9999}',
    ],
    ids=["nan", "infinity", "overflow-number"],
)
def test_check_rejects_nonfinite_values_without_server_error(
    content: bytes,
) -> None:
    with TestClient(app) as client:
        response = client.post(
            "/check",
            content=content,
            headers={"Content-Type": "application/json"},
        )

    assert response.status_code == 422
    errors = response.json()["detail"]
    assert any(error["loc"] == ["body", "source"] for error in errors)
    assert all("input" not in error for error in errors)