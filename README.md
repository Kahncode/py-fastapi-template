# 🚀 FastAPI Starter Project

A clean, opinionated starter template for building APIs with [FastAPI](https://fastapi.tiangolo.com/) in Python.
Use this project as a reference or starting point for your FastAPI or other Python API projects.

For a fully-featured example, refer to the official [Full-Stack FastAPI template](https://github.com/fastapi/full-stack-fastapi-template/).

**Features:**

- Modern Python (3.15+) support
- uv for dependency, venv and python version management
- Code quality: Ruff (lint and format), import-linter, betterleaks (secrets), pre-commit, and the same checks in CI
- Ready-to-use development scripts
- VS Code integration recommendations
- Reuseable "shared" library:
  - Typed settings from YAML and environment variables
  - Logging framework
  - Unit test framework
  - Useful middlewares
  - GCP / Cloud Run utilities
  - SFTP / GCS / S3 file storage
  - SQL database adapter using sqlalchemy

**Author:** [@kahncode](https://github.com/kahncode)

## Quickstart

1. **Install [uv](https://docs.astral.sh/uv/getting-started/installation/)**, which also installs the right Python version.

2. **Set up the development environment** (dependencies and git hooks)

   ```sh
   uv run --no-project python scripts/setup.py
   ```

3. **Run the API locally**

   Settings load from the YAML file the `CONFIG_YAML_PATH` environment variable names, so set it first:

   ```sh
   export CONFIG_YAML_PATH=api/config/config.local.yaml    # PowerShell: $env:CONFIG_YAML_PATH = "api/config/config.local.yaml"
   uv run uvicorn api.main:app --reload --port 8080
   ```

4. **Access the interactive API docs**
   - Open [http://localhost:8080/docs](http://localhost:8080/docs) in your browser for Swagger UI.
   - Or [http://localhost:8080/redoc](http://localhost:8080/redoc) for ReDoc.

## Checks

Pre-commit runs the linters on each commit, and CI (`.github/workflows/ci.yaml`) runs everything:

```sh
uv run ruff check .        # fixes what it can
uv run ruff format .
uv run lint-imports        # `shared` never imports `api`
uv run pytest              # needs the PostgreSQL binaries (pg_ctl) installed, not a running server
```

In a new repository, require the single check `ci-ok` in the branch ruleset.

## Settings

Settings are typed in `shared/core/config.py`, and an app adds its own in a subclass (`api/core/config.py`). Values come
from environment variables, then `.env`, then the YAML file. Anything missing, misspelled or of the wrong type stops the
app at startup.

- `DATABASE__URL` overrides `database.url`.
- In the YAML, `${NAME}` is replaced by the environment variable `NAME`, or by the content of the file at that path.

Routes get the database and the file storage from `get_database` and `get_file_storage` (`shared/services/service.py`).
To add a service, or another implementation of one, write its settings section and add it to that file.

## Logs and request IDs

- `local` logs to a colored console, every other environment logs JSON. If a process manager captures the output and the
  colors are lost, set `FORCE_COLOR=1`.
- Each request has an ID: the caller's `X-Request-ID` if it sent one, otherwise a new one. It is on every log line of the
  request, uvicorn's and other libraries' included, and in the response headers. A WebSocket has one ID while it is open.
- Threads do not inherit the ID, except those of `asyncio.to_thread` and of sync routes: use these instead of
  `run_in_executor`, `ThreadPoolExecutor` or `threading.Thread`.
- Each request is one "Request completed" line, with JSON bodies up to 8 KiB. Headers, query parameters and JSON keys that
  look like secrets are masked by name (`shared/core/log_masking.py`): add your own names there. A secret under an
  ordinary name, in a URL path or in free text is not detected.
- To follow a call across services, forward the ID on each HTTP client that calls one of them:

  ```python
  httpx.AsyncClient(event_hooks={"request": [forward_request_id]})  # from shared.core.logging
  ```

  For work sent through a queue, put `get_request_id()` in the message and bind it in the worker with
  `structlog.contextvars.bound_contextvars(request_id=...)`.

## Development environment with VS Code

### Running Locally

- Open this folder in [Visual Studio Code](https://code.visualstudio.com/).
- Install the [Python extension for VS Code](https://marketplace.visualstudio.com/items?itemName=ms-python.python).
- Use the built-in debugger:
  - Configure visual studio to select the python interpreter from the venv (Python: Select Interpreter command)
  - Press `F5` and select the "Run FastAPI (uvicorn)" or "Run FastAPI (fastapi run)" configuration from the dropdown.
  - The API will start and you can access the docs as above.
- You can also use the integrated terminal to run commands manually.

### Recommended Extensions

For best development experience, install these extensions:

- [Python (Microsoft)](https://marketplace.visualstudio.com/items?itemName=ms-python.python)
- [Pylance (Microsoft)](https://marketplace.visualstudio.com/items?itemName=ms-python.vscode-pylance)
- [Ruff (Astral Software)](https://marketplace.visualstudio.com/items?itemName=charliermarsh.ruff)
