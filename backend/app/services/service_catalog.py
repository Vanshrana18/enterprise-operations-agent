"""Service catalogue use cases (read-only in this stage)."""

from __future__ import annotations

import uuid
from collections.abc import Sequence

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.errors import NotFoundError
from app.persistence.models import Service
from app.services.auth import Actor


def list_services(
    session: Session, actor: Actor, *, limit: int, offset: int
) -> tuple[Sequence[Service], int]:
    scope = Service.tenant_id == actor.tenant_id
    total = session.scalar(select(func.count()).select_from(Service).where(scope)) or 0
    rows = session.scalars(
        select(Service)
        .where(scope)
        .order_by(Service.name, Service.environment)
        .limit(limit)
        .offset(offset)
    ).all()
    return rows, total


def get_service(session: Session, actor: Actor, service_id: uuid.UUID) -> Service:
    service = session.scalar(
        select(Service).where(Service.id == service_id, Service.tenant_id == actor.tenant_id)
    )
    if service is None:
        # Same response whether the service does not exist or belongs to another tenant.
        raise NotFoundError("Service not found.")
    return service
