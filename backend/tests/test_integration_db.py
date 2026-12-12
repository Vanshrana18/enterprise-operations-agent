"""PostgreSQL integration tests: pgvector, CRUD, auth, tenant isolation and audit immutability.

Requires the local PostgreSQL container (`docker compose up -d`). Skips automatically
when PostgreSQL is not reachable so unit tests can always run offline.
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select, text
from sqlalchemy.exc import DatabaseError
from sqlalchemy.orm import Session

from app.core.redaction import REDACTED
from app.domain.enums import Criticality, Environment, Severity
from app.domain.permissions import Role as RoleName
from app.main import create_app
from app.persistence.db import get_db
from app.persistence.models import AuditEvent, Role, Service, Tenant, User
from app.services.audit import TOOL_INVOCATION_RESOURCE
from app.services.auth import actor_for_user, authenticate_token, issue_token
from app.services.diagnostics import build_tool_gateway
from app.simulation.environment import Scenario, SimulatedOperationsEnvironment
from app.tools.contracts import (
    HealthStatus,
    ResourceMetricsOutput,
    ServiceHealthOutput,
    ServiceLogsOutput,
)
from app.tools.gateway import ToolOutcome
from tests.conftest import make_test_settings

pytestmark = pytest.mark.integration


def _create_user_with_token(
    session: Session, tenant: Tenant, username: str, role_name: RoleName
) -> tuple[User, str]:
    role = session.scalar(select(Role).where(Role.name == role_name))
    assert role is not None
    user = User(
        tenant_id=tenant.id,
        username=username,
        email=f"{username}.{uuid.uuid4().hex[:8]}@example.invalid",
        display_name=username.title(),
    )
    user.roles = [role]
    session.add(user)
    session.flush()
    token = issue_token(session, user, name="integration-test")
    session.flush()
    return user, token


def test_pgvector_extension_is_installed(db_session: Session) -> None:
    ext_version = db_session.scalar(
        text("SELECT extversion FROM pg_extension WHERE extname = 'vector'")
    )
    assert ext_version is not None
    distance = db_session.scalar(text("SELECT '[1,0,0]'::vector <-> '[0,1,0]'::vector"))
    assert distance is not None and distance > 1.0


def test_incident_crud_audit_and_tenant_isolation(db_session: Session) -> None:
    tenant_a = Tenant(slug=f"ta-{uuid.uuid4().hex[:8]}", name="Tenant A")
    tenant_b = Tenant(slug=f"tb-{uuid.uuid4().hex[:8]}", name="Tenant B")
    db_session.add_all([tenant_a, tenant_b])
    db_session.flush()

    _, token_a = _create_user_with_token(
        db_session, tenant_a, "alice", RoleName.OPERATIONS_ENGINEER
    )
    _, token_b = _create_user_with_token(db_session, tenant_b, "bob", RoleName.OPERATIONS_ENGINEER)

    svc_a = Service(
        tenant_id=tenant_a.id,
        name="orders-web",
        environment=Environment.TEST,
        owner_team="commerce",
        criticality=Criticality.HIGH,
    )
    db_session.add(svc_a)
    db_session.flush()

    app = create_app(make_test_settings())
    app.dependency_overrides[get_db] = lambda: db_session
    client = TestClient(app)

    # Readiness probe succeeds against PostgreSQL + pgvector
    ready = client.get("/health/ready")
    assert ready.status_code == 200
    assert ready.json()["database"] == "ok"

    # Tenant A lists services and creates an incident
    services = client.get("/api/v1/services", headers={"Authorization": f"Bearer {token_a}"})
    assert services.status_code == 200
    assert any(s["id"] == str(svc_a.id) for s in services.json()["items"])

    created = client.post(
        "/api/v1/incidents",
        headers={"Authorization": f"Bearer {token_a}"},
        json={
            "title": "orders-web returning 503",
            "description": "Synthetic outage check",
            "service_id": str(svc_a.id),
            "severity": Severity.SEV1.value,
        },
    )
    assert created.status_code == 201
    incident_id = created.json()["id"]

    # Timeline contains the incident.created audit event
    timeline = client.get(
        f"/api/v1/incidents/{incident_id}/timeline",
        headers={"Authorization": f"Bearer {token_a}"},
    )
    assert timeline.status_code == 200
    events = timeline.json()
    assert len(events) == 1
    assert events[0]["event_type"] == "incident.created"

    # Tenant B cannot see Tenant A's incident or service
    assert (
        client.get(
            f"/api/v1/incidents/{incident_id}",
            headers={"Authorization": f"Bearer {token_b}"},
        ).status_code
        == 404
    )
    assert (
        client.get(
            f"/api/v1/services/{svc_a.id}",
            headers={"Authorization": f"Bearer {token_b}"},
        ).status_code
        == 404
    )


def test_audit_events_are_append_only(db_session: Session) -> None:
    tenant = Tenant(slug=f"audit-{uuid.uuid4().hex[:8]}", name="Audit Tenant")
    db_session.add(tenant)
    db_session.flush()

    event = AuditEvent(
        tenant_id=tenant.id,
        actor_type="system",  # type: ignore[arg-type]
        actor_id="test",
        event_type="test.event",
        resource_type="incident",
        resource_id=str(uuid.uuid4()),
    )
    db_session.add(event)
    db_session.flush()

    with pytest.raises(DatabaseError, match="append-only"):
        db_session.execute(
            text("UPDATE audit_events SET event_type = 'tampered' WHERE id = :id"),
            {"id": event.id},
        )
    db_session.rollback()


def test_expired_token_is_rejected(db_session: Session) -> None:
    tenant = Tenant(slug=f"tok-{uuid.uuid4().hex[:8]}", name="Token Tenant")
    db_session.add(tenant)
    db_session.flush()
    user, _ = _create_user_with_token(db_session, tenant, "carol", RoleName.AUDITOR)
    expired = issue_token(
        db_session, user, name="expired", expires_at=datetime.now(UTC) - timedelta(minutes=1)
    )
    db_session.flush()
    assert authenticate_token(db_session, expired) is None


def test_tool_gateway_db_directory_tenant_isolation_and_audit(db_session: Session) -> None:
    tenant_a = Tenant(slug=f"gw-a-{uuid.uuid4().hex[:8]}", name="Gateway Tenant A")
    tenant_b = Tenant(slug=f"gw-b-{uuid.uuid4().hex[:8]}", name="Gateway Tenant B")
    db_session.add_all([tenant_a, tenant_b])
    db_session.flush()

    user_a, _ = _create_user_with_token(db_session, tenant_a, "alice", RoleName.OPERATIONS_ENGINEER)
    user_b, _ = _create_user_with_token(db_session, tenant_b, "bob", RoleName.OPERATIONS_ENGINEER)
    actor_a = actor_for_user(user_a)
    actor_b = actor_for_user(user_b)

    svc_a = Service(
        tenant_id=tenant_a.id,
        name="orders-web",
        environment=Environment.TEST,
        owner_team="commerce",
        criticality=Criticality.HIGH,
        attributes={"resources": ["orders-web-app", "orders-web-lb"]},
    )
    db_session.add(svc_a)
    db_session.commit()

    anchor = datetime.now(UTC)
    env = SimulatedOperationsEnvironment(Scenario.ORDERS_WEB_OUTAGE, clock=lambda: anchor)
    gw = build_tool_gateway(db_session, adapter=env)

    # 1. Tenant A reads health, logs (redacted) and metrics via JSONB resources lookup
    health = gw.invoke(actor_a, "get_service_health", {"service_id": str(svc_a.id)})
    assert health.succeeded
    assert isinstance(health.output, ServiceHealthOutput)
    assert health.output.status is HealthStatus.DOWN

    window = {
        "start": (anchor - timedelta(minutes=30)).isoformat(),
        "end": anchor.isoformat(),
    }
    logs = gw.invoke(
        actor_a,
        "query_service_logs",
        {"service_id": str(svc_a.id), "time_range": window, "min_severity": "error"},
    )
    assert logs.succeeded
    assert isinstance(logs.output, ServiceLogsOutput)
    assert REDACTED in "\n".join(e.message for e in logs.output.entries)

    metrics = gw.invoke(
        actor_a,
        "get_resource_metrics",
        {
            "resource_id": "orders-web-app",
            "metric_names": ["memory.utilization"],
            "time_range": window,
        },
    )
    assert metrics.succeeded
    assert isinstance(metrics.output, ResourceMetricsOutput)
    assert metrics.output.service_id == svc_a.id

    # 2. Tenant B cannot resolve Tenant A's service or resource
    denied_svc = gw.invoke(actor_b, "get_service_health", {"service_id": str(svc_a.id)})
    assert denied_svc.outcome is ToolOutcome.REJECTED
    assert denied_svc.error_code == "unknown_target"

    denied_res = gw.invoke(
        actor_b,
        "get_resource_metrics",
        {
            "resource_id": "orders-web-app",
            "metric_names": ["memory.utilization"],
            "time_range": window,
        },
    )
    assert denied_res.outcome is ToolOutcome.REJECTED
    assert denied_res.error_code == "unknown_target"

    # 3. Every invocation (including rejections) was persisted to audit_events
    a_events = db_session.scalars(
        select(AuditEvent).where(
            AuditEvent.tenant_id == tenant_a.id,
            AuditEvent.resource_type == TOOL_INVOCATION_RESOURCE,
        )
    ).all()
    b_events = db_session.scalars(
        select(AuditEvent).where(
            AuditEvent.tenant_id == tenant_b.id,
            AuditEvent.resource_type == TOOL_INVOCATION_RESOURCE,
        )
    ).all()
    assert len(a_events) == 3
    assert len(b_events) == 2
    assert all(e.event_type == "tool.invoked" for e in [*a_events, *b_events])
