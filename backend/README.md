# Backend — Enterprise Operations Agent

Modular FastAPI application (ADR-003). See the root [README](../README.md) for setup and
[`docs/10-engineering/`](../docs/10-engineering/) for engineering design notes.

## Package layout

| Package | Responsibility | Depends on |
|---------|----------------|-----------|
| `app/core` | Settings, clock, secret redaction, structured logging, error envelope, correlation-ID middleware | — |
| `app/domain` | `Actor`, enums, field limits, roles and permissions (pure Python, no I/O) | — |
| `app/persistence` | SQLAlchemy engine/session and ORM models | `domain` |
| `app/schemas` | Pydantic HTTP request/response contracts | `domain` |
| `app/tools` | Allowlisted tool input/output contracts, catalogue, adapter protocol and fail-closed read-only `ToolGateway` | `core`, `domain` |
| `app/simulation` | Deterministic simulated operations environment (`orders_web_outage`, `healthy`) | `core`, `tools` |
| `app/services` | Use cases: authentication, incidents, service catalogue, tool-gateway wiring, audit | `domain`, `persistence`, `schemas`, `tools`, `simulation` |
| `app/api` | FastAPI routers and dependencies (auth, permissions, paging) | `domain`, `services`, `schemas` |
| `app/devtools` | Development-only seed and diagnostic CLIs (refuse to run in production) | `persistence`, `services` |
| `alembic/` | Version-controlled schema migrations | `persistence` |

Rule: `api` → `services` → `persistence`/`domain`. Domain code never imports FastAPI,
SQLAlchemy or AI libraries.

## Common commands (PowerShell, from `backend/`)

```powershell
uv sync                                   # create .venv and install pinned dependencies
uv run python -m alembic upgrade head     # apply migrations to the development database
uv run python -m app.devtools.seed        # load the development seed dataset
uv run python -m app.devtools.seed --issue-tokens   # also print fresh API tokens (shown once)
uv run python -m app.devtools.diagnose get_service_health --service orders-web  # run via tool gateway
uv run python -m uvicorn app.main:create_app --factory --reload  # start API on http://127.0.0.1:8000
uv run python -m pytest                   # all tests (integration tests need the database)
uv run python -m pytest -m "not integration"  # unit tests only
uv run ruff check . ; uv run ruff format --check . ; uv run python -m mypy
```
