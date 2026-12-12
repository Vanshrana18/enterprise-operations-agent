# Security Baseline

Security controls implemented in the initial foundation, mapped to
[`docs/07-security/THREAT_MODEL.md`](../07-security/THREAT_MODEL.md).

## Implemented controls (current foundation)

| Control | Implementation | Where |
|---------|----------------|-------|
| Environment-based secrets | `pydantic-settings` + `SecretStr`; `.env` is git-ignored; production rejects weak/default passwords (< 16 chars or known defaults) and disables `/docs` | `backend/app/core/config.py`, `.gitignore` |
| Credential storage hygiene | Opaque 256-bit bearer tokens (`eoa_...`); only SHA-256 hashes are persisted; expiry and revocation enforced on every request | `backend/app/services/auth.py`, `backend/app/persistence/models.py` |
| Server-side RBAC (deny by default) | Explicit `Role -> frozenset[Permission]` mapping in code; unknown roles grant nothing; enforced via FastAPI dependencies | `backend/app/domain/permissions.py`, `backend/app/api/deps.py` |
| Tenant isolation | `tenants` table + `tenant_id` on users, services, incidents and audit events; composite FKs enforce same-tenant references in PostgreSQL; cross-tenant lookups return `404` | `backend/app/persistence/models.py`, `backend/alembic/versions/20261211_0001_initial_foundation_schema.py` |
| Append-only audit trail | PostgreSQL triggers reject `UPDATE`, `DELETE` and `TRUNCATE` on `audit_events`; audit metadata stores identifiers/classifications, never free-text or secrets | `backend/alembic/versions/20261211_0001_initial_foundation_schema.py`, `backend/app/services/audit.py` |
| Strict input validation | `StrictRequest` (`extra="forbid"`, `str_strip_whitespace=True`) and bounded field lengths matching DB `CHECK` constraints | `backend/app/schemas/common.py`, `backend/app/schemas/incidents.py` |
| Tool allowlisting & strict schemas | `TOOL_CATALOGUE` rejects unknown tools; `ToolInput` forbids extra keys and disables type coercion; state-changing tools must require approval and an `idempotency_key` | `backend/app/tools/contracts.py`, `backend/app/tools/catalogue.py` |
| Fail-closed read-only tool gateway | 9-step fixed pipeline: invocation budget, allowlist, RBAC permission, side-effect gate (all state-changing tools denied until Stage 4), strict arg validation (raw values excluded from audit), tenant-scoped target resolution, bounded worker timeout, pattern-based output secret redaction, fail-closed durable audit | `backend/app/tools/gateway.py`, `backend/app/core/redaction.py`, `backend/app/services/diagnostics.py` |
| Safe error handling & logging | Unified JSON error envelope; 422 drops raw submitted `input`/`ctx`; 500 hides internals; JSON logs mask sensitive keys; `X-Correlation-ID` is regex-validated before echoing | `backend/app/core/errors.py`, `backend/app/core/logging.py`, `backend/app/core/middleware.py` |
| Local network surface | Docker Compose binds PostgreSQL to `127.0.0.1` only; SQLAlchemy enforces `statement_timeout` per connection | `docker-compose.yml`, `backend/app/persistence/db.py` |

## Planned controls (upcoming stages)

- **Stage 2 (RAG):** SQL-level tenant/ACL filtering before embedding context assembly; secret scanning before embedding ingestion.
- **Stage 3 (Investigator):** Prompt-injection delimiting, structured output validation/repair, and negative tests for prompt injection in incident descriptions and runbooks.
- **Stage 4 (Policy & Execution):** Canonical argument hash binding on approvals, expiry, one-time consumption, idempotent execution ledger.
- **Pre-production:** OIDC/SSO identity provider replacing or complementing interim bearer tokens; dedicated least-privilege PostgreSQL role without DDL/trigger privileges; dependency vulnerability scanning in CI.
