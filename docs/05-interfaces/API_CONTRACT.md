# API Contract (Proposed MVP)

Base path: `/api/v1`

## Incidents
- `POST /incidents` — create incident.
- `GET /incidents` — list incidents visible to actor.
- `GET /incidents/{incident_id}` — retrieve incident.
- `GET /incidents/{incident_id}/timeline` — retrieve workflow and audit timeline.
- `POST /incidents/{incident_id}/investigations` — start/restart permitted investigation.

## Investigation
- `GET /investigations/{run_id}` — current state and findings.
- `GET /investigations/{run_id}/evidence` — evidence references.
- `GET /investigations/{run_id}/report` — final report when available.

## Approvals
- `GET /approvals/pending` — approvals assigned to current actor.
- `POST /approvals/{approval_id}/decision` — approve/reject with comment.

## Knowledge
- `POST /knowledge/documents` — upload/ingest document (admin permission).
- `GET /knowledge/search` — permission-filtered search.

## General contract rules
- Use Pydantic request/response schemas.
- Return stable error codes and correlation IDs.
- Enforce authorization on every resource access.
- Use pagination for collections.
- Use idempotency keys for action-producing requests.
- Do not expose secrets, internal prompts or unrestricted tool outputs.
- Exact schemas, status codes and examples will be added before implementation of each endpoint.
