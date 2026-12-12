# AI Architecture Foundation & Module Boundaries

This document defines the package boundaries, data contracts and trust boundaries for the
upcoming AI layers of **Enterprise Operations Agent**. Following the engineering principle
of avoiding empty placeholder classes or fake agents, only components with a real, testable
purpose exist in code today (`app/tools/` and `app/simulation/`). Each
remaining package is added in the roadmap stage that first needs it.

---

## 1. Planned AI module boundaries

All AI modules live under `backend/app/` and consume domain/service interfaces rather than
bypassing them.

| Future package | Responsibility | Owns | Must never own | Target stage |
|----------------|----------------|------|----------------|--------------|
| `app/models/` | Provider-neutral model gateway (chat completion, structured output, embeddings). Ollama first; LiteLLM optional after local validation. | Retries, timeouts, token/latency metadata, model routing | Business rules, tool execution, secrets in logs | Stage 2 (embeddings), Stage 3 (chat/structured) |
| `app/prompts/` | Versioned prompt templates & data-delimiting wrappers. | System instructions, untrusted-input framing | Inline secrets, dynamic policy overrides | Stage 3 |
| `app/schemas/ai.py` | Typed agent output contracts (observations, hypotheses, uncertainty, missing evidence, remediation proposals). | Pydantic validation & repair boundaries | Execution authority | Stage 3–4 |
| `app/retrieval/` | Knowledge ingestion (parse, normalize, chunk, embed, store in pgvector) and permission-filtered retrieval. | Tenant & ACL pre-filtering, source IDs, freshness metadata | Treating retrieved text as executable instructions | Stage 2 |
| `app/tools/` | **Implemented (Stage 1):** typed input/output contracts, `TOOL_CATALOGUE`, `OperationsAdapter` port and fail-closed read-only `ToolGateway`. **Next (Stage 4):** approval-bound state-changing execution. | Allowlist enforcement, schema validation, permission check, tenant target lookup, timeout, redaction, audit | Arbitrary shell/SQL/cloud execution | Stage 1 (read-only), Stage 4 (approved actions) |
| `app/simulation/` | **Implemented (Stage 1):** deterministic `SimulatedOperationsEnvironment` (`orders_web_outage` and `healthy` scenarios, CRC32 jitter, idempotent `restart_service`). | Replayable health, logs, metrics, deployments and simulated recovery | Real infrastructure mutations | Stage 1 |
| `app/policies/` | Deterministic policy engine (ADR-002). | Allow / deny / approval-required decisions from structured action + actor + service criticality | LLM calls | Stage 4 |
| `app/approvals/` | Human-in-the-loop approval lifecycle. | Approver identity, canonical argument hash binding, expiry, one-time consumption | Self-approval by agents | Stage 4 |
| `app/workflows/` | LangGraph stateful, checkpointed investigation graph. | Graph state, conditional branches, interrupt/resume via Postgres checkpointer | Direct DB mutation of permissions or audit | Stage 3–4 |
| `app/agents/` | Single Investigator agent first (ADR-005); specialist agents only when justified (Stage 5). | Evidence synthesis, hypothesis generation, bounded planning | Granting permissions or direct execution | Stage 3 (Investigator), Stage 5 (specialists) |
| `app/observability/` | Structured traces, redaction hooks, opt-in LangSmith export, evaluation runners. | Token/latency/error telemetry, replayable eval runs | Exporting unredacted secrets or PII | Stage 6 |

---

## 2. First investigation workflow (Stage 3–4 target)

```mermaid
flowchart LR
  intake["intake"] --> classify["classify (node)"]
  classify --> retrieve["retrieve_context (pgvector, ACL-filtered)"]
  retrieve --> diag["collect_diagnostics (read-only tools)"]
  diag --> analyse["analyse (Investigator)"]
  analyse -->|insufficient evidence| clarify["request_more_evidence / stop"]
  analyse --> plan["plan (allowlisted action)"]
  plan --> policy["policy_check (deterministic)"]
  policy -->|denied| report["report + audit"]
  policy -->|approval required| interrupt["approval_interrupt (human)"]
  interrupt -->|rejected| report
  interrupt -->|approved| exec["execute (idempotent, verified binding)"]
  exec --> verify["verify (fresh diagnostics)"]
  verify --> report
```

### Interaction rules between AI and deterministic services
1. **Untrusted boundary:** User incident descriptions, retrieved runbook chunks and raw model
   outputs are all treated as untrusted data.
2. **Pre-filtered retrieval:** `app/retrieval` filters by `tenant_id` and document permissions
   in SQL *before* any chunk is assembled into a model prompt.
3. **Allowlisted tools only:** An agent can only propose a tool name present in
   `app.tools.catalogue.TOOL_CATALOGUE`. Arguments are validated via
   `validate_tool_arguments()` in strict JSON mode before policy evaluation.
4. **Deterministic gate:** `app/policies` evaluates the validated `ActionRequest` outside the
   LLM. Every `SideEffect.STATE_CHANGING` tool requires human approval and an `idempotency_key`
   (enforced as an invariant in `ToolSpec.__post_init__`).
5. **Fresh verification:** The workflow marks an incident `resolved` only after fresh
   read-only diagnostic observations pass verification criteria.
