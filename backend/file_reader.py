"""Validate uploaded filenames and decode Python source bytes."""

from io import BytesIO
from pathlib import PureWindowsPath
from tokenize import detect_encoding

from limits import MAX_SOURCE_CHARACTERS, MAX_UPLOAD_BYTES


class SourceFileError(ValueError):
    """Report an upload that cannot be accepted as Python source."""


class SourceFileTooLargeError(SourceFileError):
    """Report an upload exceeding a byte or character limit."""


def validate_python_filename(filename: str) -> None:
    """Check the filename without opening a filesystem path."""
    name = PureWindowsPath(filename).name.casefold()

    if name.startswith(".env"):
        raise SourceFileError("Environment files are not accepted.")

    if not name.endswith(".py"):
        raise SourceFileError("Upload a Python (.py) file.")


def decode_python_source(data: bytes) -> str:
    """Decode uploaded bytes using Python source encoding rules."""
    if len(data) > MAX_UPLOAD_BYTES:
        raise SourceFileTooLargeError(
            f"The file must not exceed {MAX_UPLOAD_BYTES:,} bytes."
        )

    try:
        encoding, _ = detect_encoding(BytesIO(data).readline)
        source = data.decode(encoding)
        source.encode("utf-8")
    except (SyntaxError, UnicodeError, LookupError) as error:
        raise SourceFileError(
            "The file could not be decoded using its Python source encoding."
        ) from error

    if len(source) > MAX_SOURCE_CHARACTERS:
        raise SourceFileTooLargeError(
            f"Python source must not exceed "
            f"{MAX_SOURCE_CHARACTERS:,} characters."
        )

    return source