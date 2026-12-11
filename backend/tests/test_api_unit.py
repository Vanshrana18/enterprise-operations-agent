"""Unit tests for the FastAPI HTTP layer, auth/permission boundaries and error envelopes."""

from __future__ import annotations

import uuid
from collections.abc import Iterator
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.api.deps import get_current_actor
from app.core.request_context import CORRELATION_HEADER
from app.domain.permissions import Permission, Role, permissions_for
from app.main import create_app
from app.persistence.db import get_db
from app.services.auth import Actor
from tests.conftest import make_test_settings


def _fake_db() -> Iterator[Any]:
    yield object()


def _make_actor(*roles: Role) -> Actor:
    names = frozenset(r.value for r in roles)
    return Actor(
        user_id=uuid.uuid4(),
        tenant_id=uuid.uuid4(),
        username="test-user",
        roles=names,
        permissions=permissions_for(names),
    )


@pytest.fixture()
def client() -> TestClient:
    app = create_app(make_test_settings())
    app.dependency_overrides[get_db] = _fake_db
    return TestClient(app, raise_server_exceptions=False)


def test_liveness_returns_ok_and_correlation_id(client: TestClient) -> None:
    response = client.get("/health/live")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"
    assert CORRELATION_HEADER in response.headers
    assert len(response.headers[CORRELATION_HEADER]) >= 8


def test_valid_correlation_id_is_echoed_and_malicious_value_is_replaced(
    client: TestClient,
) -> None:
    valid_id = "req-12345678"
    r1 = client.get("/health/live", headers={CORRELATION_HEADER: valid_id})
    assert r1.headers[CORRELATION_HEADER] == valid_id

    r2 = client.get("/health/live", headers={CORRELATION_HEADER: "bad value\r\nInjected: 1"})
    assert r2.headers[CORRELATION_HEADER] != "bad value\r\nInjected: 1"


def test_missing_bearer_token_returns_401_envelope(client: TestClient) -> None:
    response = client.get("/api/v1/services")
    assert response.status_code == 401
    assert response.headers.get("www-authenticate") == "Bearer"
    body = response.json()
    assert body["error"]["code"] == "authentication_required"
    assert body["error"]["correlation_id"] == response.headers[CORRELATION_HEADER]


def test_auditor_cannot_create_incident(client: TestClient) -> None:
    client.app.dependency_overrides[get_current_actor] = lambda: _make_actor(Role.AUDITOR)  # type: ignore[attr-defined]
    response = client.post(
        "/api/v1/incidents",
        json={
            "title": "Orders web down",
            "description": "503 errors on checkout",
            "service_id": str(uuid.uuid4()),
            "severity": "sev1",
        },
    )
    assert response.status_code == 403
    assert response.json()["error"]["code"] == "permission_denied"
    assert Permission.INCIDENT_CREATE.value in response.json()["error"]["message"]


def test_validation_error_forbids_extra_fields_and_does_not_echo_input(
    client: TestClient,
) -> None:
    client.app.dependency_overrides[get_current_actor] = lambda: _make_actor(  # type: ignore[attr-defined]
        Role.OPERATIONS_ENGINEER
    )
    secret_marker = "TOP_SECRET_VALUE_SHOULD_NOT_BE_ECHOED"
    response = client.post(
        "/api/v1/incidents",
        json={
            "title": "Outage",
            "description": secret_marker,
            "service_id": str(uuid.uuid4()),
            "severity": "sev1",
            "unexpected_field": secret_marker,
        },
    )
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "request_validation_failed"
    assert secret_marker not in response.text


def test_unhandled_exception_returns_generic_500_without_internals() -> None:
    app = create_app(make_test_settings())

    @app.get("/_boom")
    def boom() -> None:
        raise RuntimeError("sensitive internal detail: db_password=xyz")

    client = TestClient(app, raise_server_exceptions=False)
    response = client.get("/_boom")
    assert response.status_code == 500
    body = response.json()
    assert body["error"]["code"] == "internal_error"
    assert "sensitive internal detail" not in response.text
    assert body["error"]["correlation_id"] == response.headers[CORRELATION_HEADER]
