"""Per-request context (correlation ID) shared by logging and error handling."""

from __future__ import annotations

import re
import uuid
from contextvars import ContextVar

CORRELATION_HEADER = "X-Correlation-ID"
_VALID_CORRELATION_ID = re.compile(r"^[A-Za-z0-9._-]{8,64}$")

_correlation_id: ContextVar[str | None] = ContextVar("correlation_id", default=None)


def new_correlation_id() -> str:
    return uuid.uuid4().hex


def accept_or_generate(candidate: str | None) -> str:
    """Use a client-supplied correlation ID only if it is well-formed; otherwise generate one.

    Untrusted header values are never reflected unless they match a strict pattern,
    which prevents log injection and header-splitting via this field.
    """
    if candidate and _VALID_CORRELATION_ID.fullmatch(candidate):
        return candidate
    return new_correlation_id()


def get_correlation_id() -> str | None:
    return _correlation_id.get()


def set_correlation_id(value: str | None) -> None:
    _correlation_id.set(value)
