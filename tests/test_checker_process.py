"""Test process isolation, timeouts and controlled checker failures."""

import subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import BoundedSemaphore, Event, Lock
from typing import Any

import pytest

import syntax_checker as checker

VALID_RESPONSE = b'{"is_valid":true,"message":"No syntax errors found.","line":null}'


@pytest.fixture(autouse=True)
def fresh_check_slots(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        checker,
        "_CHECK_SLOTS",
        BoundedSemaphore(checker.MAX_CONCURRENT_CHECKS),
    )


def test_submitted_source_cannot_write_a_file(tmp_path: Path) -> None:
    marker = tmp_path / "must_not_exist.txt"
    source = (
        "from pathlib import Path\n"
        f"Path({str(marker)!r}).write_text('executed', encoding='utf-8')\n"
    )

    result = checker.check_syntax(source)

    assert result.is_valid is True
    assert not marker.exists()


def test_real_timeout_stops_the_managed_process(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    worker = tmp_path / "sleeping_worker.py"
    worker.write_text("import time\ntime.sleep(10)\n", encoding="utf-8")

    monkeypatch.setattr(checker, "_WORKER_PATH", worker)
    monkeypatch.setattr(checker, "CHECK_TIMEOUT_SECONDS", 0.5)

    original_popen = subprocess.Popen
    processes: list[subprocess.Popen[bytes]] = []

    def track_process(*args: Any, **kwargs: Any) -> subprocess.Popen[bytes]:
        process = original_popen(*args, **kwargs)
        processes.append(process)
        return process

    monkeypatch.setattr(checker.subprocess, "Popen", track_process)

    try:
        with pytest.raises(
            checker.CheckerUnavailableError,
            match="timed out",
        ):
            checker.check_syntax("pass")

        assert len(processes) == 1
        assert processes[0].poll() is not None

    finally:
        for process in processes:
            if process.poll() is None:
                process.kill()
                process.wait(timeout=5)


@pytest.mark.parametrize(
    "failure",
    [
        OSError("private worker details"),
        subprocess.TimeoutExpired(
            ["worker"],
            5,
            output=b"private source",
        ),
    ],
    ids=["cannot-start", "timeout"],
)
def test_process_errors_are_controlled(
    monkeypatch: pytest.MonkeyPatch,
    failure: Exception,
) -> None:
    def fail(*args: Any, **kwargs: Any) -> subprocess.CompletedProcess[bytes]:
        raise failure

    monkeypatch.setattr(checker.subprocess, "run", fail)

    with pytest.raises(checker.CheckerUnavailableError) as caught:
        checker.check_syntax("pass")

    assert "private" not in str(caught.value)


def test_failed_process_cannot_return_a_valid_result(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def failed(*args: Any, **kwargs: Any) -> subprocess.CompletedProcess[bytes]:
        return subprocess.CompletedProcess([], 2, VALID_RESPONSE)

    monkeypatch.setattr(checker.subprocess, "run", failed)

    with pytest.raises(checker.CheckerUnavailableError):
        checker.check_syntax("pass")


@pytest.mark.parametrize(
    "output",
    [
        b"not JSON",
        b"[]",
        b'{"is_valid":true,"message":"ok"}',
        b'{"is_valid":true,"message":"ok","line":null,"source":"private"}',
        b'{"is_valid":1,"message":"ok","line":null}',
        b'{"is_valid":false,"message":null,"line":1}',
        b'{"is_valid":false,"message":"error","line":true}',
        b'{"is_valid":false,"message":"error","line":0}',
        b'{"is_valid":true,"message":"ok","line":1}',
        b'{"is_valid":false,"message":"\\ud800","line":1}',
        VALID_RESPONSE + b" " * checker.MAX_WORKER_RESPONSE_BYTES,
        b'{"is_valid":true,"message":"","line":null}',
        (
            b'{"is_valid":false,"message":"'
            + b"x" * (checker.MAX_MESSAGE_CHARACTERS + 1)
            + b'","line":1}'
        ),
    ],
    ids=[
        "malformed-json",
        "non-object",
        "missing-field",
        "extra-field",
        "invalid-boolean",
        "invalid-message",
        "boolean-line",
        "zero-line",
        "valid-with-error-line",
        "invalid-unicode-message",
        "oversized-response",
        "empty-message",
        "oversized-message",
    ],
)
def test_invalid_worker_results_are_controlled(
    monkeypatch: pytest.MonkeyPatch,
    output: bytes,
) -> None:
    def completed(*args: Any, **kwargs: Any) -> subprocess.CompletedProcess[bytes]:
        return subprocess.CompletedProcess([], 0, output)

    monkeypatch.setattr(checker.subprocess, "run", completed)

    with pytest.raises(checker.CheckerUnavailableError):
        checker.check_syntax("pass")


def test_failed_check_releases_its_process_slot(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls = 0

    def completed(*args: Any, **kwargs: Any) -> subprocess.CompletedProcess[bytes]:
        nonlocal calls
        calls += 1

        if calls <= checker.MAX_CONCURRENT_CHECKS + 1:
            raise OSError("cannot start")

        return subprocess.CompletedProcess([], 0, VALID_RESPONSE)

    monkeypatch.setattr(checker.subprocess, "run", completed)

    for _ in range(checker.MAX_CONCURRENT_CHECKS + 1):
        with pytest.raises(checker.CheckerUnavailableError):
            checker.check_syntax("pass")

    assert checker.check_syntax("pass").is_valid is True


def test_concurrent_checks_are_bounded_and_recover(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    all_started = Event()
    release = Event()
    lock = Lock()
    calls = 0

    def hold_worker(
        *args: Any,
        **kwargs: Any,
    ) -> subprocess.CompletedProcess[bytes]:
        nonlocal calls

        with lock:
            calls += 1
            if calls == checker.MAX_CONCURRENT_CHECKS:
                all_started.set()

        if not release.wait(timeout=5):
            raise RuntimeError("The test did not release its workers.")

        return subprocess.CompletedProcess([], 0, VALID_RESPONSE)

    monkeypatch.setattr(checker.subprocess, "run", hold_worker)

    with ThreadPoolExecutor(
        max_workers=checker.MAX_CONCURRENT_CHECKS,
    ) as pool:
        futures = [
            pool.submit(checker.check_syntax, "pass")
            for _ in range(checker.MAX_CONCURRENT_CHECKS)
        ]

        try:
            assert all_started.wait(timeout=5)

            with pytest.raises(
                checker.CheckerUnavailableError,
                match="busy",
            ):
                checker.check_syntax("pass")

            assert calls == checker.MAX_CONCURRENT_CHECKS

        finally:
            release.set()

        assert all(
            future.result(timeout=5).is_valid
            for future in futures
        )

    assert checker.check_syntax("pass").is_valid is True