"""Manage file checks and the result shown in the interface."""

from pathlib import PureWindowsPath
from typing import Any

import reflex as rx

from .api_client import CheckerError, MAX_UPLOAD_BYTES, check_python_file

UPLOAD_ID = "python-file"


class SyntaxCheckerState(rx.State):
    """Keep the checking status and result without retaining source code."""

    is_checking: bool = False
    status: str = "idle"
    checked_filename: str = ""
    message: str = ""
    line: int | None = None

    def _reset_result(self) -> None:
        """Remove the previous result before another action."""
        self.status = "idle"
        self.checked_filename = ""
        self.message = ""
        self.line = None

    def _show_error(self, message: str) -> None:
        """Prepare a readable error instead of a syntax result."""
        self._reset_result()
        self.status = "error"
        self.message = message

    @rx.event
    def clear(self):
        """Clear the selected file and previous result."""
        if self.is_checking:
            return

        self._reset_result()
        return rx.clear_selected_files(UPLOAD_ID)

    @rx.event
    def reject_upload(self, rejected_files: list[dict[str, Any]]):
        """Explain a file rejected by the browser's selection limits."""
        self._show_error(
            "Select one Python (.py) file up to 1,000,000 bytes."
        )
        return rx.clear_selected_files(UPLOAD_ID)

    @rx.event
    async def check_file(self, files: list[rx.UploadFile]):
        """Read one bounded upload, ask the API and release the selection."""
        if self.is_checking:
            return

        self._reset_result()
        self.is_checking = True
        yield

        try:
            if len(files) != 1:
                raise CheckerError("Select one Python (.py) file.")

            file = files[0]
            filename = PureWindowsPath(file.name or "").name
            normalized_name = filename.casefold()

            if normalized_name.startswith(".env"):
                raise CheckerError("Environment files are not accepted.")

            if not normalized_name.endswith(".py"):
                raise CheckerError("Select a Python (.py) file.")

            content = await file.read(MAX_UPLOAD_BYTES + 1)

            if len(content) > MAX_UPLOAD_BYTES:
                raise CheckerError(
                    "The file must not exceed 1,000,000 bytes."
                )

            result = await check_python_file(filename, content)

            self.checked_filename = filename
            self.status = "valid" if result.is_valid else "syntax_error"
            self.message = result.message
            self.line = result.line

        except CheckerError as error:
            self._show_error(str(error))

        except (OSError, ValueError):
            self._show_error(
                "The file could not be read. Please select it again."
            )

        finally:
            self.is_checking = False

            for file in files:
                await file.close()

        yield rx.clear_selected_files(UPLOAD_ID)