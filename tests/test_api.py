"""Test syntax checking through the FastAPI interface."""

from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient

from main import app


@pytest.fixture
def client() -> Iterator[TestClient]:
    with TestClient(app) as test_client:
        yield test_client


@pytest.mark.parametrize(
    ("source", "expected_valid", "expected_line"),
    [
        ("print('Hello')\n", True, None),
        ("value = 1\nif value > 0\n    print(value)\n", False, 2),
        ('raise RuntimeError("This code must not run")\n', True, None),
    ],
)
def test_check_returns_syntax_result(
    client: TestClient,
    source: str,
    expected_valid: bool,
    expected_line: int | None,
) -> None:
    response = client.post("/check", json={"source": source})

    assert response.status_code == 200

    data = response.json()
    assert set(data) == {"is_valid", "message", "line"}
    assert data["is_valid"] is expected_valid
    assert isinstance(data["message"], str)
    assert data["message"]
    assert data["line"] == expected_line


@pytest.mark.parametrize(
    "payload",
    [
        {},
        {"source": 123},
        {"source": "value = 1\n", "unexpected": True},
        {"source": " " * 100_001},
    ],
)
def test_check_rejects_invalid_requests(
    client: TestClient,
    payload: object,
) -> None:
    response = client.post("/check", json=payload)

    assert response.status_code == 422
    assert isinstance(response.json()["detail"], list)


def test_check_accepts_source_at_length_limit(client: TestClient) -> None:
    response = client.post("/check", json={"source": " " * 100_000})

    assert response.status_code == 200
    assert response.json()["is_valid"] is True