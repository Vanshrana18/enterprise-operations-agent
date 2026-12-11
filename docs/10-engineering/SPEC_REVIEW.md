# Specification Review — Baseline v0.1

**Reviewed:** 2026-12-11, before implementation started.
**Scope:** All 17 supplied Markdown documents (now under `docs/`).
**Rule:** The supplied documents are the product specification. This review does **not** rewrite them. It lists dependencies, inconsistencies, missing decisions and risks, with a proposed resolution for each. Resolutions that have already been applied in code are marked **Applied** and are also recorded as ADRs in [`../02-architecture/ADRs.md`](../02-architecture/ADRs.md).

---

## 1. Requirement dependency map

Requirements are numbered as in [`REQUIREMENTS.md`](../03-requirements/REQUIREMENTS.md) (see finding I-1 below).

```mermaid
flowchart TD
  FR02["FR-02 Identity"] --> FR03["FR-03 Authorization"]
  FR03 --> FR01["FR-01 Incident intake"]
  FR01 --> FR14["FR-14 Recovery / durable state"]
  SIM["Simulated environment adapter"] --> FR05["FR-05 Diagnostics"]
  FR03 --> FR04["FR-04 Knowledge retrieval"]
  FR03 --> FR05
  FR04 --> FR06["FR-06 Investigation"]
  FR05 --> FR06
  FR06 --> FR07["FR-07 Planning"]
  FR07 --> FR08["FR-08 Policy"]
  FR08 --> FR09["FR-09 Approval"]
  FR09 --> FR10["FR-10 Execution"]
  FR11["FR-11 Idempotency"] --> FR10
  FR10 --> FR12["FR-12 Verification"]
  FR05 --> FR12
  FR13["FR-13 Audit"] -.-> FR01
  FR13 -.-> FR09
  FR13 -.-> FR10
  FR14 -.-> FR09
```

Practical consequences for sequencing:

1. Identity, authorization, tenant scoping and audit must exist before any AI component, because every later requirement consumes them.
2. The simulated environment adapter is a prerequisite for both diagnostics (FR-05) and verification (FR-12) and must be deterministic so evaluation scenarios are replayable (PRD FR-12).
3. Policy (FR-08), approval (FR-09), idempotency (FR-11) and execution (FR-10) form one safety unit and should ship together; shipping execution without approval binding would violate the safety invariants.

---

## 2. Inconsistencies

| ID | Finding | Where | Proposed resolution | Status |
|----|---------|-------|---------------------|--------|
| I-1 | Two different FR numbering schemes. PRD has FR-01..FR-12, REQUIREMENTS has FR-01..FR-14 with different meanings (e.g. PRD FR-02 = authN + roles; REQUIREMENTS FR-02 = identity, FR-03 = authorization). | PRD §9, REQUIREMENTS | Treat `REQUIREMENTS.md` as canonical for engineering traceability (it is more granular and has acceptance criteria). PRD numbering kept as product-level goals. Tests and issues reference REQUIREMENTS IDs. | Applied (convention) |
| I-2 | Tenant isolation is required (PRD NFR privacy, RAG security, threat model trust boundary 6), but the data model only has `tenant_id` on `KnowledgeDocument` and no Tenant entity. | DATA_MODEL | Add a `tenants` table and `tenant_id` to users, services, incidents and audit events from the first migration. All queries are tenant-scoped by the actor's tenant. Retrofitting tenancy later is costly and error-prone. | Applied (ADR-009) |
| I-3 | A "Supervisor" classifies requests in the MVP journey (PRD §8 step 3, USER_FLOWS Flow A step 4), but ADR-005 and AGENT_SPECIFICATIONS say to start with one investigator and add a supervisor later. | PRD, USER_FLOWS, ADR-005 | In the MVP, "classify" is a **node** inside the single investigation graph, not a separate agent. A supervisor agent is introduced only in Roadmap Stage 5 if justified. | Proposed (Stage 3) |
| I-4 | `get_resource_metrics` takes a `resource_id`, but the data model has no Resource entity; only Service. | TOOL_CONTRACTS, DATA_MODEL | Model resources as components of a service in the simulated adapter (`service.metadata.resources`) until a real inventory integration exists. Revisit before Stage 3. | Proposed |
| I-5 | `restart_test_service` takes `approved_action_id`; the data model has both `ActionRequest.id` and `Approval.id`. Which one is meant is ambiguous. | TOOL_CONTRACTS, DATA_MODEL | Use `ActionRequest.id`; the executor loads the approval bound to that request and verifies it (see M-3). | Proposed (Stage 4) |
| I-6 | FR-01 requires the user to "select/identify an affected service", but the API contract has no endpoint for listing services. | API_CONTRACT, REQUIREMENTS | Add read-only `GET /api/v1/services` and `GET /api/v1/services/{id}`. | Applied |
| I-7 | Development guide places tests in `backend/tests/`; the engineering brief proposes a root `tests/`. | DEVELOPMENT_GUIDE | Backend tests live in `backend/tests/` (co-located with the package they test, single pytest config). A root `tests/` is created only when cross-component end-to-end tests exist. | Applied (ADR-012) |

## 3. Missing decisions

| ID | Missing decision | Proposed resolution | Status |
|----|------------------|---------------------|--------|
| M-1 | No authentication mechanism or identity provider is specified. | Interim: opaque, high-entropy bearer API tokens; only a SHA-256 hash is stored. Replace or complement with OIDC before any shared deployment. | Applied (ADR-008) |
| M-2 | Role → permission mapping is not defined. | Four roles from PRD §4 (`operations_engineer`, `incident_commander`, `platform_admin`, `auditor`) mapped to explicit permissions in code (deny by default). | Applied |
| M-3 | Approval binding fields are required by the threat model (actor, exact arguments, expiry, one-time use) but missing from `Approval`/`ActionRequest` in the data model. | Add `arguments_hash`, `expires_at`, `consumed_at` (or an execution ledger) when the approval tables are created. | Proposed (Stage 4) |
| M-4 | "Immutable audit events" has no enforcement mechanism. | Database trigger rejects `UPDATE`/`DELETE` on `audit_events`; application never mutates them. A separate least-privilege DB role is a production hardening item. | Applied (ADR-010) |
| M-5 | Incident status lifecycle and severity scale are undefined. | Provisional enums: severity `sev1`–`sev4`; status `open, investigating, awaiting_approval, remediating, verifying, resolved, unresolved, closed`. Transition rules are added with the workflow (Stage 3/4). | Applied (enums only) |
| M-6 | `WorkflowRun.state` vs LangGraph checkpointer: risk of two sources of truth for workflow state. | LangGraph Postgres checkpointer owns graph state; `workflow_runs` holds the thread reference, status and timestamps only. | Proposed (Stage 3) |
| M-7 | Embedding model and vector dimension are not chosen; a pgvector column needs a fixed dimension. | Defer the `document_chunks` table to Stage 2 after benchmarking embedding models on local hardware. The `vector` extension is enabled now. | Applied (deferred) |
| M-8 | Whether incident creation requires an idempotency key. | Not required: incident creation does not change infrastructure. Idempotency keys are mandatory for action execution (Stage 4). | Applied |
| M-9 | LangSmith is a hosted service; sending traces conflicts with "avoid sensitive data in traces" unless controlled. | Tracing is opt-in via environment, with redaction before export. Local structured logs are always on. | Proposed (Stage 6) |
| M-10 | Evidence content (logs) can contain secrets. | Redact at the tool-gateway boundary before storing evidence or adding it to prompts. | Proposed (Stage 3) |
| M-11 | MCP's position relative to the tool gateway. | Authorization, validation and audit live in the in-process tool gateway. MCP is a transport that exposes gateway tools later (Stage 5); it is never the security boundary on its own. | Applied (design) |

## 4. Implementation risks

| ID | Risk | Mitigation |
|----|------|------------|
| R-1 | Local models served by Ollama can produce unreliable structured output or tool calls. | Strict Pydantic validation, bounded repair, deterministic fallbacks, and benchmarking candidate models against the golden scenarios before choosing one. |
| R-2 | Prompt injection through incident descriptions or runbooks. | Retrieved and user text is delimited data; policy is outside the model; mandatory negative tests (TEST_AND_EVALUATION_PLAN). |
| R-3 | Approval replay or argument substitution after approval. | Hash of canonicalized arguments bound to the approval; one-time consumption; expiry. |
| R-4 | Duplicate execution after a crash between approval and execution. | Idempotency key + unique constraint in an execution ledger; resume reads ledger before acting. |
| R-5 | Scope creep into a generic agent framework. | Roadmap stage gates; only the incident vertical slice is built. |
| R-6 | Hardware limits for local LLM and embedding models. | Model gateway abstraction; benchmark before choosing; tests do not depend on a live model. |
| R-7 | Documentation drifting from implementation. | Definition of Done requires doc updates; README status table is updated per stage. |
