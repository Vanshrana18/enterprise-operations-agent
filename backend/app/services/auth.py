"""Authentication: opaque bearer API tokens (interim mechanism, ADR-008).

Tokens are 256-bit random values. Only their SHA-256 digest is stored, so a
database leak does not reveal usable credentials. Because tokens are
high-entropy random values (not passwords), a fast hash is appropriate.
"""

from __future__ import annotations

import hashlib
import secrets
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.domain.actor import Actor
from app.domain.enums import UserStatus
from app.domain.permissions import permissions_for
from app.persistence.models import ApiToken, User

__all__ = ["Actor", "actor_for_user", "authenticate_token", "hash_token", "issue_token"]

TOKEN_PREFIX = "eoa_"  # noqa: S105 - public token format prefix, not a secret
_TOKEN_BYTES = 32
_MAX_TOKEN_LENGTH = 128


def actor_for_user(user: User) -> Actor:
    """Build the Actor for an already-authenticated, active user."""
    role_names = frozenset(role.name.value for role in user.roles)
    return Actor(
        user_id=user.id,
        tenant_id=user.tenant_id,
        username=user.username,
        roles=role_names,
        permissions=permissions_for(role_names),
    )


def generate_token() -> str:
    return TOKEN_PREFIX + secrets.token_urlsafe(_TOKEN_BYTES)


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def issue_token(
    session: Session, user: User, *, name: str, expires_at: datetime | None = None
) -> str:
    """Create a token for ``user`` and return the plaintext exactly once. Caller commits."""
    token = generate_token()
    session.add(
        ApiToken(user_id=user.id, name=name, token_hash=hash_token(token), expires_at=expires_at)
    )
    return token


def authenticate_token(
    session: Session, token: str, *, now: datetime | None = None
) -> Actor | None:
    """Resolve a bearer token to an Actor, or ``None`` if it is invalid for any reason.

    The reason for rejection is deliberately not distinguished to callers.
    """
    if not token.startswith(TOKEN_PREFIX) or len(token) > _MAX_TOKEN_LENGTH:
        return None
    record = session.scalar(select(ApiToken).where(ApiToken.token_hash == hash_token(token)))
    if record is None:
        return None
    current = now or datetime.now(UTC)
    if record.revoked_at is not None:
        return None
    if record.expires_at is not None and record.expires_at <= current:
        return None
    user = record.user
    if user.status is not UserStatus.ACTIVE:
        return None
    return actor_for_user(user)
