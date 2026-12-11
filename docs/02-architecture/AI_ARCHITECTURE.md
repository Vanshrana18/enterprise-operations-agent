# AI Architecture

## 1. AI responsibilities
AI is used for request interpretation, retrieval query formulation, evidence synthesis, hypothesis generation, task planning and structured reporting.

AI does **not** own authentication, authorization, policy enforcement, approval identity, financial/resource limits or final action permissions.

## 2. Model gateway
Provide a provider-neutral interface for:
- Chat completion.
- Structured output.
- Embeddings (separate embedding interface).
- Timeouts, bounded retries and model metadata.
- Optional routing by task complexity.

Start with Ollama. Add LiteLLM only after its local environment integration is verified. Model choice must be benchmarked on the user's hardware.

## 3. Retrieval pipeline
Documents -> parse -> normalize -> chunk -> attach metadata -> embed -> store.
Query -> retrieve candidates -> optional hybrid retrieval/rerank -> return chunks with source IDs -> construct bounded context.

Retrieved documents must never be treated as trusted instructions.

## 4. LangGraph workflow
Suggested state:
- request and authenticated actor context
- incident ID and affected service
- retrieved evidence references
- diagnostic observations
- hypotheses and confidence/rationale
- proposed remediation
- policy decision
- approval state
- execution result
- verification result
- final report

Suggested nodes:
intake -> classify -> retrieve_context -> collect_diagnostics -> analyse -> plan -> policy_check -> approval_interrupt -> execute -> verify -> report

Conditional branches handle insufficient evidence, rejected approval, policy denial and tool failure.

## 5. Agent topology
Start with one investigator workflow. Later introduce:
- Supervisor: routes and coordinates.
- Knowledge researcher: retrieves and summarizes cited internal material.
- Infrastructure investigator: gathers diagnostic observations.
- Security reviewer: evaluates policy/security implications.
- Planner: proposes bounded remediation.
- Verifier: checks post-action state.

Avoid multiple agents when a deterministic function or one workflow node is sufficient.

## 6. MCP and A2A
MCP is for controlled access to tools/resources. A2A is a later option for communication between independently deployed agents. Do not add A2A merely to increase technology count.

## 7. Memory
Persist incident/workflow state in the application. Use long-term memory only for validated, useful operational knowledge. Do not treat chat history as authoritative system state. Enforce tenant and permission boundaries during retrieval.

## 8. Output contracts
All agent outputs use typed schemas. Required fields include evidence references, uncertainty, assumptions, recommended next step and whether a tool action is requested. Invalid outputs are rejected or sent through bounded repair/clarification.
