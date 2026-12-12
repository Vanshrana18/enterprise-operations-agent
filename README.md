# Enterprise Operations Agent

An AI-powered enterprise operations platform that receives operational requests, investigates
them using organisational knowledge and connected systems, coordinates specialist agents,
proposes remediation plans, enforces deterministic policy and human approval, executes
allowlisted actions, and verifies outcomes.

## Problem Statement

Enterprise teams investigate incidents by manually switching across monitoring dashboards,
logs, runbooks, ticket systems and infrastructure tools. Context is fragmented, investigation
steps are inconsistent, and recovery actions require strict authorization, auditability and
verification.

Enterprise Operations Agent coordinates this workflow through a stateful, evidence-backed AI
pipeline while keeping authentication, authorization, policy enforcement, approval binding and
execution strictly deterministic outside the LLM.

## Initial Product Scope (MVP)

**Production incident investigation and recovery in a controlled, local simulated environment**
(application availability / deployment health):

1. Accept an authenticated incident report tied to a known service.
2. Retrieve relevant runbooks and historical incidents (permission-filtered).
3. Inspect simulated read-only diagnostics (health, logs, metrics, deployments).
4. Produce structured findings separating observations from hypotheses and uncertainty.
5. Propose a bounded remediation from an allowlisted action catalogue.
6. Evaluate deterministic policy and obtain human approval.
7. Execute the approved simulated action with idempotency controls.
8. Verify recovery with fresh observations and record an immutable audit trail.

Non-goals for the MVP: unrestricted production access, a general-purpose chatbot, autonomous
destructive actions, or multi-cloud integrations from day one.

## Architecture Overview

- **Modular FastAPI backend** (`backend/app/`): single deployable application with strict
  package boundaries (`api` → `services` → `persistence` / `domain`). Microservices are
  deferred until operationally justified (ADR-003).
- **PostgreSQL 17 + pgvector** (`docker-compose.yml`): authoritative relational state,
  tenant-scoped composite foreign keys, database-enforced append-only audit events, and vector
  storage for upcoming RAG retrieval (ADR-004, ADR-009, ADR-010).
- **Deterministic security boundary**: opaque bearer API tokens (SHA-256 hashed, interim
  ADR-008), deny-by-default server-side RBAC, strict Pydantic schemas (`extra="forbid"`), and
  an allowlisted tool catalogue (`backend/app/tools/`).
- **AI layer (staged)**: provider-neutral model gateway starting with Ollama, pgvector RAG,
  single LangGraph Investigator workflow before specialist agents, and MCP for controlled tool
  interoperability. See [`docs/10-engineering/AI_MODULE_BOUNDARIES.md`](docs/10-engineering/AI_MODULE_BOUNDARIES.md).

## Technology Stack

| Layer | Current / Planned Baseline |
|-------|----------------------------|
| Backend | Python 3.13, FastAPI, Pydantic v2, SQLAlchemy 2.0, Alembic, `pg8000`, `uv` |
| Database | PostgreSQL 17 + `pgvector` (Docker Compose) |
| AI (upcoming) | Ollama, LangChain, LangGraph, embeddings, structured outputs, MCP |
| Quality & Security | `pytest`, `httpx`, `ruff`, `mypy`, LangSmith (opt-in, Stage 6) |
| Frontend (Stage 7) | React |
| Dev Environment | Windows, VS Code, PowerShell (no WSL required) |

## Local Setup (Windows / PowerShell)

### 1. Environment file
```powershell
Copy-Item .env.example .env
# Edit .env and set POSTGRES_PASSWORD (never commit .env)
```

### 2. Start PostgreSQL + pgvector
Ensure Docker Desktop is running, then:
```powershell
.\scripts\db.ps1 start
```
See [`docs/10-engineering/DATABASE_OPERATIONS.md`](docs/10-engineering/DATABASE_OPERATIONS.md)
for start, stop, reset, migration and seed commands.

### 3. Backend setup, migrations and seed
```powershell
cd backend
uv sync --python 3.13
uv run python -m alembic upgrade head
uv run python -m app.devtools.seed --issue-tokens
```

### 4. Run API and tests
```powershell
cd backend
uv run python -m uvicorn app.main:create_app --factory --reload
# In another terminal:
uv run python -m pytest                        # unit + PostgreSQL integration tests
uv run python -m pytest -m "not integration"   # offline unit tests only
uv run ruff check . ; uv run ruff format --check . ; uv run python -m mypy
```

## Implementation Status

Planned capabilities are **not** marked as completed.

| Area | Status | Notes |
|------|--------|-------|
| Product & architecture documentation | **Completed** | All 17 baseline docs under `docs/`, plus engineering spec review, ADRs 008–012, AI module boundaries, security baseline, DB ops guide |
| Repository & Docker Compose DB definition | **Completed** | PostgreSQL 17 + `pgvector:0.8.1-pg17`, init script for `eoa_test`, `scripts/db.ps1` |
| Initial DB schema & migrations | **Completed** | Alembic `0001`: `pgvector`, `tenants`, `roles`, `users`, `user_roles`, `api_tokens`, `services`, `incidents`, append-only `audit_events` |
| Backend foundation & Incident/Service API | **Completed** | FastAPI app, config validation, structured JSON logging, correlation IDs, error envelopes, RBAC, `/health/live`, `/health/ready`, `/api/v1/services`, `/api/v1/incidents`, dev seed CLI |
| Tool contracts & allowlist catalogue | **Completed** | Strict input/output schemas & invariants for all 5 MVP tools (`backend/app/tools/`) |
| Simulated ops adapter & read-only tool gateway | **Completed** | Deterministic `SimulatedOperationsEnvironment` (`orders_web_outage`, `healthy`), 9-step fail-closed `ToolGateway` (budget, allowlist, RBAC, side-effect gate, strict validation, tenant lookup, timeout, secret redaction, durable audit), `app.devtools.diagnose` CLI |
| Knowledge ingestion & pgvector RAG | **Not started** | Next milestone (Stage 2) |
| Model gateway & Investigator LangGraph workflow | **Not started** | Stage 3 |
| Deterministic policy engine, approvals, execution & verification | **Not started** | Stage 4 |
| Specialist agents & MCP exposure | **Not started** | Stage 5 |
| LangSmith tracing & golden scenario evaluations | **Not started** | Stage 6 |
| React incident console & CI/CD | **Not started** | Stage 7 |

## Documentation Index

- Product: [`PRD.md`](docs/01-product/PRD.md), [`ROADMAP.md`](docs/01-product/ROADMAP.md)
- Architecture: [`SYSTEM_ARCHITECTURE.md`](docs/02-architecture/SYSTEM_ARCHITECTURE.md), [`AI_ARCHITECTURE.md`](docs/02-architecture/AI_ARCHITECTURE.md), [`ADRs.md`](docs/02-architecture/ADRs.md)
- Requirements & Data: [`REQUIREMENTS.md`](docs/03-requirements/REQUIREMENTS.md), [`USER_FLOWS.md`](docs/03-requirements/USER_FLOWS.md), [`DATA_MODEL.md`](docs/04-data/DATA_MODEL.md)
- Interfaces & AI: [`API_CONTRACT.md`](docs/05-interfaces/API_CONTRACT.md), [`TOOL_CONTRACTS.md`](docs/05-interfaces/TOOL_CONTRACTS.md), [`AGENT_SPECIFICATIONS.md`](docs/06-ai/AGENT_SPECIFICATIONS.md), [`RAG_DESIGN.md`](docs/06-ai/RAG_DESIGN.md)
- Security, Quality & Delivery: [`THREAT_MODEL.md`](docs/07-security/THREAT_MODEL.md), [`TEST_AND_EVALUATION_PLAN.md`](docs/08-quality/TEST_AND_EVALUATION_PLAN.md), [`DEVELOPMENT_GUIDE.md`](docs/09-delivery/DEVELOPMENT_GUIDE.md), [`DEFINITION_OF_DONE.md`](docs/09-delivery/DEFINITION_OF_DONE.md)
- Engineering notes: [`SPEC_REVIEW.md`](docs/10-engineering/SPEC_REVIEW.md), [`AI_MODULE_BOUNDARIES.md`](docs/10-engineering/AI_MODULE_BOUNDARIES.md), [`SECURITY_BASELINE.md`](docs/10-engineering/SECURITY_BASELINE.md), [`DATABASE_OPERATIONS.md`](docs/10-engineering/DATABASE_OPERATIONS.md)
