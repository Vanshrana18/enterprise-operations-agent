# Data Model (Initial Logical Model)

This is a logical starting point; physical schema and migrations will be designed during implementation.

## Core entities
- **User:** id, email/username, display_name, status.
- **Role:** id, name.
- **UserRole:** user_id, role_id.
- **Service:** id, name, environment, owner_team, criticality, metadata.
- **Incident:** id, title, description, service_id, severity, status, created_by, created_at, updated_at.
- **WorkflowRun:** id, incident_id, workflow_type, state, status, started_at, completed_at.
- **EvidenceItem:** id, incident_id, source_type, source_reference, observed_at, content, trust/quality metadata.
- **KnowledgeDocument:** id, title, source, version, tenant_id, permissions, ingested_at.
- **DocumentChunk:** id, document_id, chunk_index, text, metadata, embedding.
- **Hypothesis:** id, incident_id, statement, rationale, confidence, status.
- **RemediationPlan:** id, incident_id, summary, impact, risk, rollback_plan, status.
- **ActionRequest:** id, plan_id, action_type, validated_arguments, idempotency_key, status.
- **Approval:** id, action_request_id, requested_by, approver_id, decision, comment, decided_at.
- **ExecutionRecord:** id, action_request_id, executor, started_at, completed_at, result, status.
- **VerificationRecord:** id, execution_record_id, checks, result, verified_at.
- **AuditEvent:** id, actor_type, actor_id, event_type, resource_type, resource_id, timestamp, metadata.

## Important relationships
- One service can have many incidents.
- One incident can have many workflow runs, evidence items, hypotheses and plans.
- A plan can contain one or more action requests.
- An action request may have an approval and execution record.
- A knowledge document has many chunks.
- Audit events reference the relevant actor and resource.

## Design rules
- Store authoritative operational state relationally.
- Store source references and timestamps for evidence.
- Keep tenant and document access metadata available to retrieval filters.
- Never store secrets in embeddings or model prompts.
- Use immutable audit events for security-relevant actions.
