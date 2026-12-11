# Product Roadmap

## Stage 0 — Definition and repository setup
- Confirm MVP incident scenario and safety boundaries.
- Create repository, documentation and issue backlog.
- Define sample services, incidents, runbooks and expected outcomes.

## Stage 1 — Operational foundation
- Incident and service domain model.
- API for incident intake and status.
- User roles and authorization model.
- Simulated service state, logs and health diagnostics.

## Stage 2 — Knowledge and retrieval
- Document ingestion and metadata.
- Chunking and embeddings.
- PostgreSQL/pgvector retrieval.
- Source-grounded answers and retrieval evaluation.

## Stage 3 — First AI investigation workflow
- Model adapter and structured output.
- One investigator agent.
- Tool schemas and validation.
- LangGraph stateful workflow and persistence.

## Stage 4 — Planning and controlled action
- Diagnosis and remediation plan schema.
- Deterministic policy engine.
- Approval interrupt and resume.
- Simulated allowlisted executor.
- Post-action verification.

## Stage 5 — Specialist agents and MCP
- Add specialist agents only where separate responsibilities are justified.
- Expose diagnostic capabilities through MCP.
- Add supervisor coordination and failure handling.

## Stage 6 — Quality and observability
- LangSmith tracing.
- Evaluation dataset and regression suite.
- Adversarial prompt/tool tests.
- Latency, reliability and cost measurements.

## Stage 7 — Product experience and deployment
- React incident console.
- Docker Compose development environment.
- CI pipeline.
- Later: Kubernetes, Helm, cloud deployment and external integrations.

## Later extensions
- Security incident investigations.
- Employee IT support workflows.
- Deployment/change management.
- External ticketing and collaboration integrations.
- A2A for independently deployed agent services, if a real interoperability requirement emerges.

## Release rule
A stage is complete only when its acceptance criteria and tests pass. Roadmap items are plans, not implemented features.
