"""Service catalogue use cases (read-only in this stage) and the tool-target directory."""

from __future__ import annotations

import uuid
from collections.abc import Sequence

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.errors import NotFoundError
from app.domain.actor import Actor
from app.persistence.models import Service
from app.tools.adapter import ServiceRef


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


class DbServiceDirectory:
    """Resolves tool targets from the service catalogue, scoped to the actor's tenant."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def find_service(self, actor: Actor, service_id: uuid.UUID) -> ServiceRef | None:
        row = self._session.execute(
            select(Service.id, Service.name).where(
                Service.id == service_id, Service.tenant_id == actor.tenant_id
            )
        ).first()
        return ServiceRef(id=row.id, name=row.name) if row else None

    def find_service_for_resource(self, actor: Actor, resource_id: str) -> ServiceRef | None:
        """Find the service whose ``metadata.resources`` lists ``resource_id``.

        Fails closed: if the resource is ambiguous within the tenant, nothing is returned.
        """
        rows = self._session.execute(
            select(Service.id, Service.name)
            .where(
                Service.tenant_id == actor.tenant_id,
                Service.attributes["resources"].contains([resource_id]),
            )
            .limit(2)
        ).all()
        if len(rows) != 1:
            return None
        return ServiceRef(id=rows[0].id, name=rows[0].name)
