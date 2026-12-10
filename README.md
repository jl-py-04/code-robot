# Code Robot

A **Python** syntax checker built with **FastAPI** and **Reflex**.
Upload one `.py` file to check its syntax and see the first compiler error with
its reported line. The interface supports light and dark themes.

This portfolio project focuses on Python backend development, input validation,
bounded processing and communication between a web interface and a separate API.
Submitted programs are compiled without being executed. Runtime behavior,
installed imports, program logic and the security of submitted code are outside
the checker's scope.

## Live demo

Try the [live Code Robot](https://code-robot.hardware-jl-py.dev/).

Status: live.

## Features

- Upload one Python file, including supported Python encoding declarations and
  UTF-8 byte-order marks.
- Receive a valid-syntax result or the first compiler error and reported line.
- Check source in a separate process with a timeout and bounded concurrency.
- Enforce request-body, file-size and decoded-character limits.
- Apply production limits to HTTP requests, uploads and WebSocket traffic.
- Switch between light and dark themes and reset the result with **Clear**.
- Run **89 automated test cases** covering the API, checker and request guards.
- Use the application without a database or saved history of checks.

## Architecture

```text
Browser
  -> Reflex interface and server-side state
    -> Separate FastAPI REST API
      -> Isolated Python syntax-checking process
```

Reflex handles the interface, file selection and result display. Its HTTP client
sends the selected file to FastAPI. The API validates the input, decodes the
source and asks a separate Python process to compile it without execution.

Upload handles are closed after processing. Framework upload handling can use
temporary storage; the application does not keep a database or source history.

The live deployment uses Caddy for HTTPS/WSS, Granian for the Reflex service and
Uvicorn for the separate checking API. The application services listen on
loopback interfaces behind the proxy. Deployment controls are documented in
[Security notes](SECURITY.md).

## Technology stack

The declared Python packages are pinned in [requirements.txt](requirements.txt)
and [requirements-dev.txt](requirements-dev.txt):

| Package | Version | Purpose | License |
| --- | --- | --- | --- |
| [FastAPI](https://pypi.org/project/fastapi/0.165.2/) | 0.165.2 | Separate checking API | MIT |
| [Reflex](https://pypi.org/project/reflex/0.11.0/) | 0.11.0 | Python web interface and state | Apache-2.0 |
| [Uvicorn](https://pypi.org/project/uvicorn/0.55.0/) | 0.55.0 | ASGI server for the checking API | BSD-3-Clause |
| [python-multipart](https://pypi.org/project/python-multipart/0.0.34/) | 0.0.34 | Multipart form and file parsing | Apache-2.0 |
| [HTTPX](https://pypi.org/project/httpx/0.29.0/) | 0.29.0 | HTTP calls from Reflex to FastAPI | BSD-3-Clause |
| [Pydantic](https://pypi.org/project/pydantic/2.14.4/) | 2.14.4 | Request and response validation | MIT |
| [pytest](https://pypi.org/project/pytest/9.2.0/) | 9.2.0 | Automated tests | MIT |

Reflex generates a frontend using React and additional JavaScript packages. Its
persisted package manifest and lockfile are in
[frontend/reflex.lock](frontend/reflex.lock). Versions, license sources and
selected supporting dependencies are listed in
[Third-party notices](THIRD_PARTY_NOTICES.md).

## Project structure

```text
code_robot/
|-- backend/                  # API, source validation and checking processes
|   |-- main.py
|   |-- syntax_checker.py
|   `-- _syntax_worker.py
|-- frontend/
|   |-- rxconfig.py            # Reflex configuration
|   |-- code_robot_ui/        # Components, state, HTTP client and request guards
|   |-- assets/               # Robot favicon
|   `-- reflex.lock/          # Persisted frontend package manifest and lockfile
|-- tests/                    # API, checker and production-guard test cases
|-- requirements.txt          # Runtime Python dependencies
|-- requirements-dev.txt      # Test dependency
|-- pytest.ini                # Test discovery and import paths
|-- SECURITY.md
|-- LICENSE
`-- THIRD_PARTY_NOTICES.md
```

## Local development

Use **Python 3.15**. The commands below assume Windows PowerShell and the project
folder `C:\Python\code_robot`; adjust the path for your own checkout.

### Install Python dependencies

From the project root:

```powershell
py -3.15 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt -r requirements-dev.txt
```

These requirements files describe the selected Python packages. Additional
packages are installed as dependencies; the frontend has its own persisted
lockfile. No database or external AI API is required.

### Start FastAPI

Use a PowerShell terminal and start the API first:

```powershell
Set-Location -LiteralPath "C:\Python\code_robot"
.\.venv\Scripts\Activate.ps1
Set-Location backend
python -m uvicorn main:app --reload
```

- API status: [http://127.0.0.1:8000/](http://127.0.0.1:8000/)
- Availability check: [http://127.0.0.1:8000/health](http://127.0.0.1:8000/health)
- Interactive API documentation: [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs)

### Start Reflex

Open a second PowerShell terminal:

```powershell
Set-Location -LiteralPath "C:\Python\code_robot"
.\.venv\Scripts\Activate.ps1
Set-Location frontend
$env:REFLEX_ENV_FILE = ""
python -m reflex run --env dev
```

Open [http://localhost:3000](http://localhost:3000), choose a file and select
**Check syntax**. **Clear** resets the selection and result. Stop each local
service with `Ctrl+C` in its terminal.

The separate API uses port **8000**. Reflex's internal service and WebSocket use
port **8001**. The HTTP client defaults to the local API and accepts a deployment
override through `CODE_ROBOT_API_BASE_URL`. The commands above are for local
development; public deployment uses the production controls in
[Security notes](SECURITY.md).

## API overview and limits

| Method | Endpoint | Purpose |
| --- | --- | --- |
| `GET` | `/` | API start message |
| `GET` | `/health` | Basic availability check |
| `POST` | `/check` | Check JSON containing a `source` string |
| `POST` | `/check-file` | Check one multipart file under the field `file` |

Results contain `is_valid`, `message` and `line`; `line` is `null` when unavailable.
Both valid syntax and an ordinary syntax error return HTTP `200`.

Rejected file types or encodings return `400`; size violations return `413`;
missing or invalid required input returns `422`. A busy, timed-out or failed
checking process returns `503`.

Each check accepts **one `.py` file**, up to **1,000,000 bytes** and
**100,000 decoded characters**. Syntax follows the backend's Python version.
The worker has a **five-second timeout** and the API allows **two concurrent
checks per worker**. The production guard also limits request rates, active
connections and upload duration; see [Security notes](SECURITY.md) for the full
limits and deployment assumptions.

## Tests

From the project root with the virtual environment activated:

```powershell
python -m pytest -q
```

| Test file | Cases | Focus |
| --- | ---: | --- |
| `test_api.py` | 8 | API routes, results and error lines |
| `test_api_service_errors.py` | 3 | Controlled checker service failures |
| `test_checker_process.py` | 20 | Separate processes, timeout, concurrency and result validation |
| `test_file_upload.py` | 21 | File types, encodings, size bounds and cleanup |
| `test_frontend_upload_limits.py` | 6 | Request-body limits around the Reflex upload service |
| `test_production_limits.py` | 14 | Production quotas, proxy trust, WebSockets and upload deadlines |
| `test_request_limits.py` | 5 | API request-body boundaries |
| `test_syntax_checker.py` | 8 | Syntax results, line reporting and non-execution |
| `test_validation_errors.py` | 4 | Safe validation responses |
| **Total** | **89** | |

The suite includes ordinary syntax checks, real subprocess timeouts,
non-execution checks and isolated API/request-guard tests. It does not need
running development servers. Public browser checks are separate and do not
replace the automated suite. The tests do not establish that arbitrary submitted
code has correct logic or that a deployment is free of vulnerabilities.

## Security

Submitted programs are not executed. Worker limits, body bounds, concurrency
controls and the production proxy configuration are described in
[Security notes](SECURITY.md).

The frontend lockfile retains two known development/build-tool advisories in
`minimatch`. Their reviewed reachability, compatibility constraints and update
decisions are documented there. Advisory lookups and passing tests are scoped
checks rather than a guarantee of security.

## License and acknowledgements

The original project code is licensed under the [MIT License](LICENSE).
Copyright (c) 2026 jl-py-04.

Dependencies retain their own licenses and copyright notices. See
[Third-party notices](THIRD_PARTY_NOTICES.md) for the package overview, license
identifiers and upstream references.

This project was developed with AI assistance.

Author: [jl-py-04](https://github.com/jl-py-04).
