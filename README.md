# Code Robot

A Python syntax checker built with **FastAPI** and **Reflex**. Upload one `.py`
file to see whether its syntax is valid, or view the first compiler error and its
reported line. The interface supports light and dark themes.

Submitted programs are compiled without being executed. Runtime behavior,
installed imports, program logic and the security of submitted code are outside
the checker's scope.

## Live demo

[Open Code Robot](https://code-robot.hardware-jl-py.dev)

Status: live.

## Features

- File upload with Python encoding detection, including UTF-8 BOM and coding declarations.
- Clear results with `is_valid`, a message and an optional error line.
- Separate checking processes with a timeout and bounded concurrency.
- Server-side request, file-size and character limits.
- Production guards for HTTP requests, uploads and WebSocket traffic.
- No application database or saved history of checks.

The Reflex interface calls a separate FastAPI backend over HTTP. The backend
starts a Python syntax worker and returns its result.

## Run locally

Development and tests use **Python 3.15**. From the project root in PowerShell:

```powershell
py -3.15 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt -r requirements-dev.txt
```

The commands below assume `C:\Python\code_robot`; adjust the first path if needed.
Use two PowerShell terminals and start FastAPI first.

### Terminal 1: FastAPI

```powershell
Set-Location -LiteralPath "C:\Python\code_robot"
.\.venv\Scripts\Activate.ps1
Set-Location backend
python -m uvicorn main:app --reload
```

### Terminal 2: Reflex

```powershell
Set-Location -LiteralPath "C:\Python\code_robot"
.\.venv\Scripts\Activate.ps1
Set-Location frontend
$env:REFLEX_ENV_FILE = ""
python -m reflex run --env dev
```

Open [Code Robot](http://localhost:3000), choose a file and select **Check syntax**.
**Clear** resets the selection and result. Stop each service with `Ctrl+C`.

The separate API uses port **8000**; Reflex's internal service and WebSocket use
port **8001**. These commands start local development services. Public deployment
requires the production controls described in [Security notes](SECURITY.md).

## API and limits

| Method | Endpoint | Purpose |
| --- | --- | --- |
| `GET` | `/` | API start message |
| `GET` | `/health` | Basic availability check |
| `POST` | `/check` | JSON containing a `source` string |
| `POST` | `/check-file` | One multipart file under the field `file` |

Explore the full contract in [API documentation](http://127.0.0.1:8000/docs).
Results contain `is_valid`, `message` and `line`; `line` is `null` when unavailable.
Both valid syntax and an ordinary syntax error return HTTP `200`.

Rejected file types or encodings return `400`; size violations return `413`;
missing or invalid required input returns `422`. A busy, timed-out or failed
checking process returns `503`.

Each check accepts **one `.py` file**, up to **1,000,000 bytes** and
**100,000 decoded characters**. Syntax follows the backend's Python version.
Detailed request and process limits are listed in [Security notes](SECURITY.md).

## Tests

From the project root with the virtual environment activated:

```powershell
python -m pytest -q
```

The suite contains **89 tests** covering syntax and line reporting, input
validation, encoding and upload limits, the Reflex upload boundary, real process
timeouts, bounded concurrency, non-execution, service errors, upload cleanup and
the production HTTP, upload and WebSocket guard.

## Security

The frontend lockfile retains two known development/build-tool advisories in
`minimatch`. Their reviewed reachability, compatibility constraints and deployment
assumptions are documented in [Security notes](SECURITY.md). Advisory lookups and
passing tests do not establish that a deployment is free of vulnerabilities.

## Project structure

```text
backend/     FastAPI routes, validation and the isolated syntax worker
frontend/    Reflex components, upload state, HTTP client and production guard
tests/       Automated application and process-boundary tests
```

## License

Released under the [MIT License](LICENSE). Copyright (c) 2026 jl-py-04.
Third-party dependencies retain their respective licenses.

## Acknowledgement

This project was developed with AI assistance.

Author: [jl-py-04](https://github.com/jl-py-04).
