"""Test Python file uploads through the FastAPI interface."""

import codecs
from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient

from limits import (
    MAX_SOURCE_CHARACTERS,
    MAX_UPLOAD_BYTES,
    MAX_UPLOAD_REQUEST_BYTES,
)
from main import app


@pytest.fixture
def client() -> Iterator[TestClient]:
    with TestClient(app) as test_client:
        yield test_client


@pytest.mark.parametrize(
    ("filename", "content", "expected_valid", "expected_line"),
    [
        ("example.py", 'label = "café"\n'.encode("utf-8"), True, None),
        ("empty.py", b"", True, None),
        ("EXAMPLE.PY", b"pass\n", True, None),
        ("example.py", b"value = 1\nif value > 0\n    pass\n", False, 2),
        ("example.py", b'raise RuntimeError("Must not run")\n', True, None),
        ("example.py", codecs.BOM_UTF8 + b"pass\n", True, None),
        ("example.py", b'# coding: latin-1\nlabel = "caf\xe9"\n', True, None),
    ],
    ids=[
        "utf8",
        "empty-file",
        "uppercase-extension",
        "syntax-error-line",
        "source-not-executed",
        "utf8-bom",
        "latin1-declaration",
    ],
)
def test_upload_returns_syntax_result(
    client: TestClient,
    filename: str,
    content: bytes,
    expected_valid: bool,
    expected_line: int | None,
) -> None:
    response = client.post("/check-file", files={"file": (filename, content)})

    assert response.status_code == 200
    result = response.json()
    assert set(result) == {"is_valid", "message", "line"}
    assert result["is_valid"] is expected_valid
    assert result["line"] == expected_line
    assert isinstance(result["message"], str)
    assert result["message"]


@pytest.mark.parametrize(
    ("filename", "content"),
    [
        ("example.txt", b"pass\n"),
        (".env.py", b"pass\n"),
        ("example.py", b"\xff"),
        ("example.py", b"# coding: no_such_encoding\npass\n"),
        ("example.py", codecs.BOM_UTF8 + b"# coding: latin-1\npass\n"),
        ("example.py", b'# coding: unicode_escape\nvalue = "\\ud800"\n'),
    ],
    ids=[
        "wrong-extension",
        "synthetic-environment-filename",
        "invalid-utf8",
        "unknown-encoding",
        "conflicting-bom",
        "invalid-unicode-character",
    ],
)
def test_upload_rejects_invalid_files(
    client: TestClient,
    filename: str,
    content: bytes,
) -> None:
    response = client.post("/check-file", files={"file": (filename, content)})

    assert response.status_code == 400
    assert isinstance(response.json()["detail"], str)
    assert response.json()["detail"]


def test_upload_accepts_source_at_character_limit(client: TestClient) -> None:
    content = b"#" + b"a" * (MAX_SOURCE_CHARACTERS - 1)

    response = client.post(
        "/check-file", files={"file": ("example.py", content)}
    )

    assert response.status_code == 200
    assert response.json()["is_valid"] is True


@pytest.mark.parametrize(
    ("size", "limit_name"),
    [
        (MAX_SOURCE_CHARACTERS + 1, "characters"),
        (MAX_UPLOAD_BYTES + 1, "bytes"),
    ],
    ids=["character-limit", "file-byte-limit"],
)
def test_upload_rejects_oversized_files(
    client: TestClient,
    size: int,
    limit_name: str,
) -> None:
    response = client.post(
        "/check-file", files={"file": ("example.py", b"a" * size)}
    )

    assert response.status_code == 413
    assert limit_name in response.json()["detail"]


def test_upload_rejects_oversized_request(client: TestClient) -> None:
    # Keep file contents small to test the request limit independently.
    filename = "a" * (MAX_UPLOAD_REQUEST_BYTES + 1) + ".py"

    response = client.post(
        "/check-file", files={"file": (filename, b"pass\n")}
    )

    assert response.status_code == 413


def test_upload_requires_a_file(client: TestClient) -> None:
    response = client.post("/check-file")

    assert response.status_code == 422
    assert isinstance(response.json()["detail"], list)


@pytest.mark.parametrize("second_field", ["file", "other"])
def test_upload_rejects_multiple_files(
    client: TestClient,
    second_field: str,
) -> None:
    response = client.post(
        "/check-file",
        files=[
            ("file", ("one.py", b"pass\n")),
            (second_field, ("two.py", b"pass\n")),
        ],
    )

    assert response.status_code == 400


def test_upload_rejects_extra_form_fields(client: TestClient) -> None:
    response = client.post(
        "/check-file",
        files={"file": ("example.py", b"pass\n")},
        data={"note": "unexpected"},
    )

    assert response.status_code == 400