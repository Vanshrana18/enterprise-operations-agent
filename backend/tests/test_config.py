"""Unit tests for configuration validation and secret hygiene."""

from __future__ import annotations

import pytest
from pydantic import SecretStr, ValidationError

from app.core.config import Settings


def _base_kwargs() -> dict[str, object]:
    return {
        "app_env": "development",
        "postgres_user": "eoa",
        "postgres_password": SecretStr("local-dev-password"),
        "postgres_db": "eoa",
        "postgres_test_db": "eoa_test",
    }


def test_secret_password_is_not_exposed_in_repr() -> None:
    settings = Settings(_env_file=None, **_base_kwargs())  # type: ignore[arg-type]
    assert "local-dev-password" not in repr(settings)
    assert "local-dev-password" not in str(settings)


def test_test_database_must_differ_from_primary_database() -> None:
    kwargs = _base_kwargs()
    kwargs["postgres_test_db"] = "eoa"
    with pytest.raises(ValidationError, match="POSTGRES_TEST_DB must differ"):
        Settings(_env_file=None, **kwargs)  # type: ignore[arg-type]


@pytest.mark.parametrize("weak", ["postgres", "password", "changeme", "short-pass"])
def test_production_rejects_weak_passwords(weak: str) -> None:
    kwargs = _base_kwargs()
    kwargs["app_env"] = "production"
    kwargs["postgres_password"] = SecretStr(weak)
    with pytest.raises(ValidationError, match="too weak for APP_ENV=production"):
        Settings(_env_file=None, **kwargs)  # type: ignore[arg-type]


def test_production_forces_api_docs_off() -> None:
    kwargs = _base_kwargs()
    kwargs["app_env"] = "production"
    kwargs["api_docs_enabled"] = True
    kwargs["postgres_password"] = SecretStr("a-long-random-production-password-12345")
    settings = Settings(_env_file=None, **kwargs)  # type: ignore[arg-type]
    assert settings.api_docs_enabled is False
