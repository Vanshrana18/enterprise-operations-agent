from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, status

from app.api.deps import DbSession, PagingParams, require_permission
from app.domain.permissions import Permission
from app.schemas.common import Page
from app.schemas.incidents import IncidentCreate, IncidentRead, TimelineEvent
from app.services import incidents as incident_service
from app.services.auth import Actor

router = APIRouter(prefix="/incidents", tags=["incidents"])

IncidentCreator = Annotated[Actor, Depends(require_permission(Permission.INCIDENT_CREATE))]
IncidentReader = Annotated[Actor, Depends(require_permission(Permission.INCIDENT_READ))]


@router.post("", response_model=IncidentRead, status_code=status.HTTP_201_CREATED)
def create_incident(db: DbSession, actor: IncidentCreator, body: IncidentCreate) -> IncidentRead:
    incident = incident_service.create_incident(db, actor, body)
    return IncidentRead.model_validate(incident)


@router.get("", response_model=Page[IncidentRead])
def list_incidents(
    db: DbSession, actor: IncidentReader, paging: PagingParams
) -> Page[IncidentRead]:
    rows, total = incident_service.list_incidents(
        db, actor, limit=paging.limit, offset=paging.offset
    )
    return Page[IncidentRead](
        items=[IncidentRead.model_validate(r) for r in rows],
        total=total,
        limit=paging.limit,
        offset=paging.offset,
    )


@router.get("/{incident_id}", response_model=IncidentRead)
def get_incident(db: DbSession, actor: IncidentReader, incident_id: uuid.UUID) -> IncidentRead:
    return IncidentRead.model_validate(incident_service.get_incident(db, actor, incident_id))


@router.get("/{incident_id}/timeline", response_model=list[TimelineEvent])
def get_incident_timeline(
    db: DbSession, actor: IncidentReader, incident_id: uuid.UUID
) -> list[TimelineEvent]:
    events = incident_service.get_incident_timeline(db, actor, incident_id)
    return [TimelineEvent.model_validate(e) for e in events]
