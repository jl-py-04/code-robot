"""Test service errors and upload cleanup when checking is unavailable."""

from io import BytesIO

import pytest
from fastapi import UploadFile
from fastapi.testclient import TestClient

import main
from syntax_checker import CheckerUnavailableError, SyntaxCheckResult


@pytest.mark.parametrize("endpoint", ["/check", "/check-file"])
def test_api_returns_service_error_when_checker_is_unavailable(
    monkeypatch: pytest.MonkeyPatch,
    endpoint: str,
) -> None:
    message = "The checker is busy. Please try again shortly."

    def unavailable(
        source: str,
        filename: str = "<string>",
    ) -> SyntaxCheckResult:
        raise CheckerUnavailableError(message)

    monkeypatch.setattr(main, "check_syntax", unavailable)

    with TestClient(main.app) as client:
        if endpoint == "/check":
            response = client.post(endpoint, json={"source": "pass"})
        else:
            response = client.post(
                endpoint,
                files={"file": ("example.py", b"pass")},
            )

    assert response.status_code == 503
    assert response.json() == {"detail": message}
    assert response.headers["Retry-After"] == "1"


def test_upload_is_closed_when_checker_fails(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def unavailable(
        source: str,
        filename: str = "<string>",
    ) -> SyntaxCheckResult:
        raise CheckerUnavailableError("The checker is unavailable.")

    monkeypatch.setattr(main, "check_syntax", unavailable)
    content = BytesIO(b"pass")
    upload = UploadFile(file=content, filename="example.py")

    with pytest.raises(CheckerUnavailableError):
        main.check_file(upload)

    assert content.closed