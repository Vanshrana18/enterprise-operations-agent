"""Development seed dataset.

Usage (from ``backend/``)::

    uv run python -m app.devtools.seed                 # idempotent upsert of seed data
    uv run python -m app.devtools.seed --issue-tokens  # also issue one API token per seed user

Everything created here is clearly identifiable as seed data: the tenant slug is
``dev-seed``, users have ``@example.invalid`` addresses and services carry
``{"seed": "dev"}`` in their metadata. The command refuses to run when
``APP_ENV=production``. Tokens are printed once and only their hashes are stored.
"""

from __future__ import annotations

import argparse
import sys
from dataclasses import dataclass
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.domain.enums import Criticality, Environment
from app.domain.permissions import Role as RoleName
from app.persistence.db import build_engine
from app.persistence.models import Role, Service, Tenant, User
from app.services.auth import issue_token

SEED_TENANT_SLUG = "dev-seed"
SEED_MARKER: dict[str, Any] = {"seed": "dev"}


@dataclass(frozen=True)
class SeedUser:
    username: str
    display_name: str
    role: RoleName


SEED_USERS = (
    SeedUser("alice", "Alice (Operations Engineer)", RoleName.OPERATIONS_ENGINEER),
    SeedUser("bob", "Bob (Incident Commander)", RoleName.INCIDENT_COMMANDER),
    SeedUser("carol", "Carol (Auditor)", RoleName.AUDITOR),
    SeedUser("dave", "Dave (Platform Admin)", RoleName.PLATFORM_ADMIN),
)

# Simulated services for the first incident scenario (see evals/scenarios/).
SEED_SERVICES: tuple[dict[str, Any], ...] = (
    {
        "name": "orders-web",
        "environment": Environment.TEST,
        "owner_team": "commerce-platform",
        "criticality": Criticality.HIGH,
        "attributes": {
            **SEED_MARKER,
            "description": "Customer-facing order web front end (simulated).",
            "resources": ["orders-web-app", "orders-web-lb"],
            "runbook": "RB-ORDERS-WEB-001",
        },
    },
    {
        "name": "inventory-api",
        "environment": Environment.TEST,
        "owner_team": "supply-chain",
        "criticality": Criticality.MEDIUM,
        "attributes": {
            **SEED_MARKER,
            "description": "Inventory lookup API used by orders-web (simulated).",
            "resources": ["inventory-api-app", "inventory-db"],
        },
    },
    {
        "name": "payments-gateway",
        "environment": Environment.TEST,
        "owner_team": "payments",
        "criticality": Criticality.CRITICAL,
        "attributes": {
            **SEED_MARKER,
            "description": "Payment authorisation gateway (simulated).",
            "resources": ["payments-gateway-app"],
        },
    },
)


def seed(session: Session, *, issue_tokens: bool) -> dict[str, str]:
    """Idempotently create the seed tenant, users and services. Returns issued tokens."""
    tenant = session.scalar(select(Tenant).where(Tenant.slug == SEED_TENANT_SLUG))
    if tenant is None:
        tenant = Tenant(slug=SEED_TENANT_SLUG, name="Development Seed Tenant")
        session.add(tenant)
        session.flush()

    roles = {r.name: r for r in session.scalars(select(Role))}
    tokens: dict[str, str] = {}
    for spec in SEED_USERS:
        user = session.scalar(
            select(User).where(User.tenant_id == tenant.id, User.username == spec.username)
        )
        if user is None:
            user = User(
                tenant_id=tenant.id,
                username=spec.username,
                email=f"{spec.username}.dev-seed@example.invalid",
                display_name=spec.display_name,
            )
            session.add(user)
        user.roles = [roles[spec.role]]
        session.flush()
        if issue_tokens:
            tokens[spec.username] = issue_token(session, user, name="dev-seed")

    for svc in SEED_SERVICES:
        existing = session.scalar(
            select(Service).where(
                Service.tenant_id == tenant.id,
                Service.name == svc["name"],
                Service.environment == svc["environment"],
            )
        )
        if existing is None:
            session.add(Service(tenant_id=tenant.id, **svc))
        else:
            existing.owner_team = svc["owner_team"]
            existing.criticality = svc["criticality"]
            existing.attributes = svc["attributes"]

    session.commit()
    return tokens


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Load the development seed dataset.")
    parser.add_argument(
        "--issue-tokens",
        action="store_true",
        help="issue a new API token for each seed user and print it once",
    )
    args = parser.parse_args(argv)

    settings = get_settings()
    if settings.app_env == "production":
        print("Refusing to seed: APP_ENV=production.", file=sys.stderr)
        return 2

    engine = build_engine(settings)
    try:
        with Session(engine) as session:
            tokens = seed(session, issue_tokens=args.issue_tokens)
    finally:
        engine.dispose()

    print(f"Seed data loaded into database '{settings.postgres_db}' (tenant '{SEED_TENANT_SLUG}').")
    if tokens:
        print("\nAPI tokens (shown once; store them securely, they cannot be recovered):")
        for username, token in tokens.items():
            print(f"  {username:<6} {token}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
