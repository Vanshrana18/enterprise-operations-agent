# Enterprise Operations Agent

An AI-powered enterprise operations system that receives operational requests, investigates them using organisational knowledge and connected systems, coordinates specialist agents, proposes actions, obtains required approval, executes permitted actions, and verifies outcomes.

## Initial product scope

The first end-to-end capability is **production incident investigation and recovery in a controlled environment**.

The platform will initially:
1. Accept an incident request.
2. Identify the affected service and incident context.
3. Retrieve relevant runbooks and historical incidents.
4. Inspect simulated application and infrastructure telemetry.
5. Coordinate investigation steps.
6. Produce an evidence-backed diagnosis and remediation plan.
7. Enforce authorization and human approval.
8. Execute a safe, simulated remediation.
9. Verify the result and create an audit record.

## Non-goals for the first release
- Unrestricted autonomous access to production.
- A general-purpose employee chatbot.
- A generic agent framework with no domain workflow.
- Supporting every cloud provider and enterprise application from day one.
- Autonomous destructive actions.

## Proposed stack
- Python, FastAPI, Pydantic
- PostgreSQL and pgvector
- Redis when asynchronous work or caching requires it
- Ollama initially; model gateway abstraction
- LangChain and LangGraph
- MCP for controlled tool access
- React frontend
- LangSmith and structured application telemetry
- Docker first; Kubernetes and cloud deployment later

## Documentation
- `docs/01-product/PRD.md`
- `docs/01-product/ROADMAP.md`
- `docs/02-architecture/SYSTEM_ARCHITECTURE.md`
- `docs/02-architecture/AI_ARCHITECTURE.md`
- `docs/02-architecture/ADRs.md`
- `docs/03-requirements/REQUIREMENTS.md`
- `docs/03-requirements/USER_FLOWS.md`
- `docs/04-data/DATA_MODEL.md`
- `docs/05-interfaces/API_CONTRACT.md`
- `docs/05-interfaces/TOOL_CONTRACTS.md`
- `docs/06-ai/AGENT_SPECIFICATIONS.md`
- `docs/06-ai/RAG_DESIGN.md`
- `docs/07-security/THREAT_MODEL.md`
- `docs/08-quality/TEST_AND_EVALUATION_PLAN.md`
- `docs/09-delivery/DEVELOPMENT_GUIDE.md`
- `docs/09-delivery/DEFINITION_OF_DONE.md`

## Status
Project definition and architecture are proposed baselines. Implementation status must be updated as features are actually built; planned capabilities must not be described as completed.
