"""The authenticated principal on whose authority an operation runs."""

from __future__ import annotations

import uuid
from dataclasses import dataclass

from app.domain.permissions import Permission


@dataclass(frozen=True, slots=True)
class Actor:
    """Constructed only by the authentication layer; agents act with a user's Actor."""

    user_id: uuid.UUID
    tenant_id: uuid.UUID
    username: str
    roles: frozenset[str]
    permissions: frozenset[Permission]

    def has(self, permission: Permission) -> bool:
        return permission in self.permissions
