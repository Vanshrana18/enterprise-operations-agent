from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends

from app.api.deps import DbSession, PagingParams, require_permission
from app.domain.permissions import Permission
from app.schemas.common import Page
from app.schemas.services import ServiceRead
from app.services import service_catalog
from app.services.auth import Actor

router = APIRouter(prefix="/services", tags=["services"])

ServiceReader = Annotated[Actor, Depends(require_permission(Permission.SERVICE_READ))]


@router.get("", response_model=Page[ServiceRead])
def list_services(db: DbSession, actor: ServiceReader, paging: PagingParams) -> Page[ServiceRead]:
    rows, total = service_catalog.list_services(db, actor, limit=paging.limit, offset=paging.offset)
    return Page[ServiceRead](
        items=[ServiceRead.model_validate(r) for r in rows],
        total=total,
        limit=paging.limit,
        offset=paging.offset,
    )


@router.get("/{service_id}", response_model=ServiceRead)
def get_service(db: DbSession, actor: ServiceReader, service_id: uuid.UUID) -> ServiceRead:
    return ServiceRead.model_validate(service_catalog.get_service(db, actor, service_id))
