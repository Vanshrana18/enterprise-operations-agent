# System Architecture

## 1. Architectural principles
- Start with a modular application; split services only when operationally justified.
- Keep business state and permissions in conventional application services.
- Treat LLM output as untrusted input.
- Keep authorization and action policy deterministic.
- Separate observation, planning, approval, execution and verification.
- Make workflows persistent, traceable and resumable.

## 2. Logical components
1. **API layer:** receives requests and serves incident state.
2. **Identity/access layer:** authenticates users and checks permissions.
3. **Incident domain service:** owns incidents, services, status and lifecycle.
4. **Workflow orchestrator:** manages long-running investigation state.
5. **AI/model adapter:** abstracts local or hosted model calls.
6. **Knowledge service:** ingests and retrieves runbooks and incident documents.
7. **Tool gateway:** exposes typed, allowlisted operational capabilities.
8. **Policy service:** determines which actions are permitted and which require approval.
9. **Approval service:** records approver identity and decision.
10. **Execution service:** performs approved actions with idempotency controls.
11. **Verification service:** observes the environment after execution.
12. **Audit/observability:** records traces, events, metrics and action history.

## 3. High-level flow
User -> API -> Identity/Authorization -> Incident Service -> Workflow Orchestrator
Workflow -> Knowledge Retrieval + Diagnostic Tools -> Investigation Result
Investigation Result -> Remediation Planner -> Policy Evaluation
Policy Evaluation -> Approval (when required) -> Execution -> Verification
All stages -> Audit and Observability

## 4. Data ownership
- PostgreSQL: users, roles, incidents, services, workflow references, approvals, action records and audit metadata.
- pgvector: document chunks and embedding vectors, with tenant/source metadata.
- Redis: optional transient coordination, caching or queue support; not the sole source of durable workflow state.
- Object/file storage: original knowledge documents when needed.

## 5. Trust boundaries
- User input and uploaded documents are untrusted.
- Retrieved text is untrusted data, not executable instruction.
- Model output is untrusted until schema-validated and policy-checked.
- Tool gateway is a security boundary.
- Execution service accepts only approved action requests.
- External integrations have separate credentials and scoped permissions.

## 6. Initial deployment topology
For the MVP, use one Python backend with modular packages, PostgreSQL/pgvector, optional Redis, Ollama and a simulated operations adapter. Add separate workers/services only when asynchronous workloads or isolation requirements justify them.

## 7. Failure handling
- Persist workflow checkpoints.
- Use bounded retries for transient failures.
- Do not retry non-idempotent actions blindly.
- Require idempotency keys for action execution.
- Distinguish tool failure from a negative diagnostic result.
- Stop safely when evidence is insufficient or policy checks fail.
