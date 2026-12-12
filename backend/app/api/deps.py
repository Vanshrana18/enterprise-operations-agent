"""Shared FastAPI dependencies: database session, authentication, authorization, paging."""

from __future__ import annotations

from collections.abc import Callable
from typing import Annotated

from fastapi import Depends, Query
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.errors import AuthenticationError, PermissionDeniedError
from app.domain.actor import Actor
from app.domain.permissions import Permission
from app.persistence.db import get_db
from app.schemas.common import MAX_PAGE_SIZE
from app.services.auth import authenticate_token

DbSession = Annotated[Session, Depends(get_db)]

# auto_error=False so that missing credentials produce our standard 401 envelope.
_bearer = HTTPBearer(auto_error=False, description="Opaque API token (eoa_...)")


def get_current_actor(
    db: DbSession,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)],
) -> Actor:
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise AuthenticationError()
    actor = authenticate_token(db, credentials.credentials)
    if actor is None:
        raise AuthenticationError()
    return actor


CurrentActor = Annotated[Actor, Depends(get_current_actor)]


def require_permission(permission: Permission) -> Callable[[Actor], Actor]:
    """Dependency factory: the endpoint runs only if the actor holds ``permission``."""

    def _check(actor: CurrentActor) -> Actor:
        if not actor.has(permission):
            raise PermissionDeniedError(f"Missing permission: {permission.value}")
        return actor

    return _check


class Paging:
    def __init__(
        self,
        limit: Annotated[int, Query(ge=1, le=MAX_PAGE_SIZE)] = 20,
        offset: Annotated[int, Query(ge=0, le=1_000_000)] = 0,
    ) -> None:
        self.limit = limit
        self.offset = offset


PagingParams = Annotated[Paging, Depends()]
