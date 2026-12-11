# Local Database Operations (Windows / PowerShell)

Local development uses PostgreSQL 17 with the `pgvector` extension (`pgvector/pgvector:0.8.1-pg17`)
managed by Docker Compose. No WSL shell is required.

## Prerequisites
1. Docker Desktop installed and running (Linux containers engine active).
2. Repository-root `.env` created from `.env.example`:
   ```powershell
   Copy-Item .env.example .env
   ```
   Edit `.env` to set `POSTGRES_PASSWORD`. Never commit `.env`.

## Common operations (from repository root)

Using the helper script [`scripts/db.ps1`](../../scripts/db.ps1):

```powershell
.\scripts\db.ps1 start      # start PostgreSQL + pgvector container and wait until healthy
.\scripts\db.ps1 status     # check container status and pg_isready
.\scripts\db.ps1 migrate    # run Alembic migrations (upgrade head) on development DB
.\scripts\db.ps1 seed       # load idempotent dev-seed tenant, users and services
.\scripts\db.ps1 seed -IssueTokens  # load seed data and print one-time API tokens
.\scripts\db.ps1 stop       # stop container (preserves data in named volume eoa_pgdata)
.\scripts\db.ps1 reset      # stop, DELETE local volume, restart, migrate and seed
```

Equivalent direct commands:

```powershell
docker compose up -d
docker compose ps
docker compose down          # keeps volume
docker compose down -v       # deletes volume
```

## Test database
`infra/postgres/init/01-create-test-database.sh` creates `POSTGRES_TEST_DB` (default `eoa_test`)
automatically when the volume is first initialised. `pytest` runs Alembic migrations against
`eoa_test` and wraps each integration test in a rolled-back transaction.
