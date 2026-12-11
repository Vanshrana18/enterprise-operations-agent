# Architecture Decision Records (ADRs)

## ADR-001: Start with a controlled incident-response workflow
**Status:** Proposed  
**Decision:** The first product capability is production incident investigation and recovery in a simulated environment.  
**Reason:** It is concrete, demonstrable and exercises retrieval, orchestration, tool use, approvals and verification without requiring broad enterprise integrations.  
**Consequences:** Other operations domains are deferred.

## ADR-002: Keep policy enforcement outside the LLM
**Status:** Proposed  
**Decision:** Authorization, risk limits and action eligibility are deterministic application logic.  
**Reason:** Model-generated decisions are not a security boundary.  
**Consequences:** Agents can propose actions but cannot grant themselves permissions.

## ADR-003: Start with a modular backend
**Status:** Proposed  
**Decision:** Begin with a modular FastAPI application rather than microservices.  
**Reason:** Lower operational complexity while domain boundaries are still evolving.  
**Consequences:** Extract workers/services only when isolation or scale justifies it.

## ADR-004: Use PostgreSQL with pgvector initially
**Status:** Proposed  
**Decision:** Use PostgreSQL for operational records and pgvector for semantic retrieval.  
**Reason:** Reduces infrastructure count and supports relational plus vector workloads.  
**Consequences:** Reassess if retrieval scale or workload requirements outgrow this design.

## ADR-005: Begin with one agent workflow
**Status:** Proposed  
**Decision:** Build one stateful investigator before adding specialist agents.  
**Reason:** Multi-agent architecture adds coordination and evaluation complexity.  
**Consequences:** Agent boundaries must be justified by independent responsibilities.

## ADR-006: Use MCP for controlled tool access
**Status:** Proposed  
**Decision:** Expose selected operational capabilities through typed, permission-checked tools; MCP may provide the interoperability layer.  
**Reason:** Separates reasoning from system access.  
**Consequences:** Every tool needs schema validation, authorization, logging and limits.

## ADR-007: Defer A2A
**Status:** Proposed  
**Decision:** Do not use A2A in the first MVP.  
**Reason:** Initial agents can be orchestrated inside one application.  
**Consequences:** Revisit when agents are independently deployed or need cross-platform collaboration.

## ADR-008: Interim opaque bearer API tokens
**Status:** Accepted (interim)  
**Decision:** Authenticate API requests with 256-bit random bearer tokens (`eoa_...`), storing only their SHA-256 hash in PostgreSQL.  
**Reason:** The initial specification requires authenticated actors on every request (FR-02) without specifying an identity provider. Storing only hashes avoids plaintext credential exposure while keeping local development simple.  
**Consequences:** Replace or complement with OIDC/SSO before any shared or production deployment.

## ADR-009: Enforce tenant scoping from the first migration
**Status:** Accepted  
**Decision:** Introduce a `tenants` table and `tenant_id` columns on `users`, `services`, `incidents` and `audit_events` in migration `0001`, with composite foreign keys enforcing same-tenant references.  
**Reason:** Tenant isolation is a core security requirement; retrofitting tenancy after tables and workflows accumulate is high-risk.  
**Consequences:** Every service query takes an explicit `Actor` and scopes by `actor.tenant_id`.

## ADR-010: Enforce append-only audit events in PostgreSQL
**Status:** Accepted  
**Decision:** Attach `BEFORE UPDATE OR DELETE` and `BEFORE TRUNCATE` triggers on `audit_events` that raise `insufficient_privilege`.  
**Reason:** Application-only immutability can be bypassed accidentally; database triggers guarantee append-only behaviour during development and testing.  
**Consequences:** Production deployments should additionally restrict application DB roles from altering triggers.

## ADR-011: Use pure-Python pg8000 driver for SQLAlchemy on Windows
**Status:** Accepted  
**Decision:** Use `postgresql+pg8000` instead of `psycopg[binary]` as the default PostgreSQL driver.  
**Reason:** On Windows with Smart App Control / Application Control enabled, `psycopg-binary`'s native DLL (`pq.pyd`) is blocked from loading. `pg8000` is pure Python, officially supported by SQLAlchemy 2.0, and requires no native compilation or WSL.  
**Consequences:** Connection-level `statement_timeout` is applied via a SQLAlchemy `connect` event listener so it remains driver-portable.

## ADR-012: Co-locate backend tests and manage dependencies with uv
**Status:** Accepted  
**Decision:** Place backend tests in `backend/tests/` and manage the Python 3.13 virtual environment and lockfile (`backend/uv.lock`) with `uv`.  
**Reason:** Keeps backend packaging, pytest, ruff and mypy self-contained with reproducible pinned versions. A root `tests/` directory will be added only when cross-component end-to-end tests exist.  
**Consequences:** All backend commands run from `backend/` via `uv run ...`.
