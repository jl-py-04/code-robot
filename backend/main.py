import json

from fastapi import FastAPI, HTTPException, Request, UploadFile
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, Response

from file_reader import (
    SourceFileError,
    SourceFileTooLargeError,
    decode_python_source,
    validate_python_filename,
)
from limits import (
    MAX_JSON_REQUEST_BYTES,
    MAX_UPLOAD_BYTES,
    MAX_UPLOAD_REQUEST_BYTES,
)
from schemas import SyntaxCheckRequest
from syntax_checker import (
    CheckerUnavailableError,
    SyntaxCheckResult,
    check_syntax,
)

app = FastAPI(
    title="Code Robot API",
    version="0.1.0",
    max_body_size=MAX_JSON_REQUEST_BYTES,
)


@app.exception_handler(CheckerUnavailableError)
async def checker_unavailable_handler(
    request: Request,
    error: CheckerUnavailableError,
) -> JSONResponse:
    """Return a service error without claiming that the source is invalid."""
    return JSONResponse(
        status_code=503,
        content={"detail": str(error)},
        headers={"Retry-After": "1"},
    )


@app.exception_handler(RequestValidationError)
async def validation_error_handler(
    request: Request,
    error: RequestValidationError,
) -> Response:
    """Return validation errors without echoing submitted values."""
    details = [
        {
            "type": item["type"],
            "loc": item["loc"],
            "msg": item["msg"],
        }
        for item in error.errors()
    ]

    return Response(
        content=json.dumps(
            {"detail": jsonable_encoder(details)},
            ensure_ascii=True,
            allow_nan=False,
        ),
        status_code=422,
        media_type="application/json",
    )


@app.get("/")
def read_root() -> dict[str, str]:
    """Return the API start message."""
    return {"message": "Code Robot API is running"}


@app.get("/health")
def health_check() -> dict[str, str]:
    """Report that the API is running."""
    return {"status": "ok"}


@app.post("/check", response_model=SyntaxCheckResult)
def check_code(request: SyntaxCheckRequest) -> SyntaxCheckResult:
    """Check submitted Python source without executing it."""
    return check_syntax(request.source)


@app.post(
    "/check-file",
    response_model=SyntaxCheckResult,
    max_body_size=MAX_UPLOAD_REQUEST_BYTES,
    form_limits={"max_files": 1, "max_fields": 0},
)
def check_file(file: UploadFile) -> SyntaxCheckResult:
    """Check one uploaded Python file without retaining its contents."""
    try:
        validate_python_filename(file.filename or "")
        data = file.file.read(MAX_UPLOAD_BYTES + 1)
        source = decode_python_source(data)

        return check_syntax(source, filename="<uploaded>")

    except SourceFileTooLargeError as error:
        raise HTTPException(
            status_code=413,
            detail=str(error),
        ) from error

    except SourceFileError as error:
        raise HTTPException(
            status_code=400,
            detail=str(error),
        ) from error

    finally:
        file.file.close()