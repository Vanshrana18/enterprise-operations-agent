# Development Guide

## Working environment
- Windows with VS Code and PowerShell.
- Python virtual environment.
- Git and GitHub.
- Docker Desktop.
- Ollama for local model experiments.

Do not require WSL for the initial development path.

## Suggested repository layout
```text
enterprise-operations-agent/
├── backend/
│   ├── app/
│   │   ├── api/
│   │   ├── core/
│   │   ├── domain/
│   │   ├── services/
│   │   ├── workflows/
│   │   ├── agents/
│   │   ├── retrieval/
│   │   ├── tools/
│   │   ├── policies/
│   │   └── persistence/
│   └── tests/
├── frontend/
├── docs/
├── evals/
├── scripts/
├── infra/
├── .env.example
├── .gitignore
└── README.md
```

## Development rules
- Build one vertical slice at a time.
- Write tests for policy and domain logic before connecting agents.
- Keep secrets in environment variables or a secret manager; never commit them.
- Pin dependencies and record runtime versions.
- Use migrations for database changes.
- Add an issue for each feature and link commits/PRs.
- Keep documentation aligned with implemented behavior.
- Do not claim planned features as completed.

## Suggested first implementation sequence
1. Create repository and Python environment.
2. Implement incident/service domain models.
3. Add PostgreSQL persistence and migrations.
4. Implement incident API and basic authorization.
5. Create a deterministic simulated service/diagnostic adapter.
6. Add runbook ingestion and retrieval.
7. Add one investigator workflow.
8. Add policy, approval, simulated execution and verification.
