"""Incident use cases: intake, retrieval and timeline (FR-01, FR-13)."""

from __future__ import annotations

import uuid
from collections.abc import Sequence

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.errors import DomainValidationError, NotFoundError
from app.domain.enums import IncidentStatus
from app.persistence.models import AuditEvent, Incident, Service
from app.schemas.incidents import IncidentCreate
from app.services.audit import record_user_event
from app.services.auth import Actor

INCIDENT_RESOURCE = "incident"


def create_incident(session: Session, actor: Actor, data: IncidentCreate) -> Incident:
    """Create an incident and its audit event atomically."""
    service = session.scalar(
        select(Service).where(Service.id == data.service_id, Service.tenant_id == actor.tenant_id)
    )
    if service is None:
        raise DomainValidationError("service_id does not refer to a known service.")

    incident = Incident(
        id=uuid.uuid4(),
        tenant_id=actor.tenant_id,
        service_id=service.id,
        title=data.title,
        description=data.description,
        severity=data.severity,
        status=IncidentStatus.OPEN,
        created_by=actor.user_id,
    )
    session.add(incident)
    record_user_event(
        session,
        actor,
        event_type="incident.created",
        resource_type=INCIDENT_RESOURCE,
        resource_id=str(incident.id),
        # Identifiers and classifications only; the free-text description is not copied.
        metadata={
            "service_id": str(service.id),
            "severity": data.severity.value,
            "status": IncidentStatus.OPEN.value,
        },
    )
    session.commit()
    session.refresh(incident)
    return incident


def get_incident(session: Session, actor: Actor, incident_id: uuid.UUID) -> Incident:
    incident = session.scalar(
        select(Incident).where(Incident.id == incident_id, Incident.tenant_id == actor.tenant_id)
    )
    if incident is None:
        # Same response whether the incident does not exist or belongs to another tenant.
        raise NotFoundError("Incident not found.")
    return incident


def list_incidents(
    session: Session, actor: Actor, *, limit: int, offset: int
) -> tuple[Sequence[Incident], int]:
    scope = Incident.tenant_id == actor.tenant_id
    total = session.scalar(select(func.count()).select_from(Incident).where(scope)) or 0
    rows = session.scalars(
        select(Incident)
        .where(scope)
        .order_by(Incident.created_at.desc(), Incident.id)
        .limit(limit)
        .offset(offset)
    ).all()
    return rows, total


def get_incident_timeline(
    session: Session, actor: Actor, incident_id: uuid.UUID
) -> Sequence[AuditEvent]:
    incident = get_incident(session, actor, incident_id)
    return session.scalars(
        select(AuditEvent)
        .where(
            AuditEvent.tenant_id == actor.tenant_id,
            AuditEvent.resource_type == INCIDENT_RESOURCE,
            AuditEvent.resource_id == str(incident.id),
        )
        .order_by(AuditEvent.occurred_at, AuditEvent.id)
    ).all()
