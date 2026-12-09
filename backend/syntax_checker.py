"""Check Python syntax in a separate, time-limited process."""

import json
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path
from threading import BoundedSemaphore

CHECK_TIMEOUT_SECONDS = 5.0
MAX_CONCURRENT_CHECKS = 2
MAX_WORKER_RESPONSE_BYTES = 16_384
MAX_MESSAGE_CHARACTERS = 1_000

_WORKER_PATH = Path(__file__).with_name("_syntax_worker.py").resolve()
_CHECK_SLOTS = BoundedSemaphore(MAX_CONCURRENT_CHECKS)


class CheckerUnavailableError(RuntimeError):
    """Report a check that could not be completed."""


@dataclass(frozen=True)
class SyntaxCheckResult:
    """Describe the result of a Python syntax check."""

    is_valid: bool
    message: str
    line: int | None = None


def _read_result(output: bytes) -> SyntaxCheckResult:
    """Accept only the expected result from the trusted worker."""
    try:
        if len(output) > MAX_WORKER_RESPONSE_BYTES:
            raise ValueError("Response limit exceeded.")

        payload = json.loads(output.decode("utf-8"))

        if not isinstance(payload, dict):
            raise ValueError("Expected an object.")

        if set(payload) != {"is_valid", "message", "line"}:
            raise ValueError("Unexpected result fields.")

        is_valid = payload["is_valid"]
        message = payload["message"]
        line = payload["line"]

        if type(is_valid) is not bool:
            raise ValueError("Expected a boolean result.")

        if not isinstance(message, str) or not message.strip():
            raise ValueError("Expected a message.")

        if len(message) > MAX_MESSAGE_CHARACTERS:
            raise ValueError("Message limit exceeded.")

        message.encode("utf-8")

        if line is not None and (type(line) is not int or line < 1):
            raise ValueError("Invalid line number.")

        if is_valid and line is not None:
            raise ValueError("A valid result cannot have an error line.")

        return SyntaxCheckResult(is_valid, message, line)

    except (ValueError, RecursionError) as error:
        raise CheckerUnavailableError(
            "The checker returned an unexpected response. Please try again."
        ) from error


def check_syntax(
    source: str,
    filename: str = "<string>",
) -> SyntaxCheckResult:
    """Check source without executing it or waiting for a busy worker."""
    if not _CHECK_SLOTS.acquire(blocking=False):
        raise CheckerUnavailableError(
            "The checker is busy. Please try again shortly."
        )

    try:
        try:
            completed = subprocess.run(
                [
                    sys.executable,
                    "-I",
                    "-S",
                    "-B",
                    "-W",
                    "ignore",
                    str(_WORKER_PATH),
                    filename,
                ],
                input=source.encode("utf-8"),
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
                timeout=CHECK_TIMEOUT_SECONDS,
                check=False,
                shell=False,
            )

        except subprocess.TimeoutExpired as error:
            raise CheckerUnavailableError(
                "The syntax check timed out. Please try again."
            ) from error

        except (OSError, UnicodeError) as error:
            raise CheckerUnavailableError(
                "The checker is currently unavailable. Please try again shortly."
            ) from error

        if completed.returncode != 0:
            raise CheckerUnavailableError(
                "The checker could not complete this file. Please try again."
            )

        return _read_result(completed.stdout)

    finally:
        _CHECK_SLOTS.release()