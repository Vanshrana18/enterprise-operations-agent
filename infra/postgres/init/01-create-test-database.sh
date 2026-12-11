#!/bin/bash
# Runs once, when the PostgreSQL data volume is first initialised.
# Creates the separate database used by the automated test suite.
# Extensions (e.g. pgvector) are enabled by Alembic migrations, not here,
# so that schema changes stay version-controlled in one place.
set -euo pipefail

if [ -n "${POSTGRES_TEST_DB:-}" ]; then
  echo "Creating test database '${POSTGRES_TEST_DB}'"
  psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" \
    -v test_db="$POSTGRES_TEST_DB" <<-'EOSQL'
	SELECT format('CREATE DATABASE %I', :'test_db')
	WHERE NOT EXISTS (SELECT 1 FROM pg_database WHERE datname = :'test_db')\gexec
EOSQL
fi
