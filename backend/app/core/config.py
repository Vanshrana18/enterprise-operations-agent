"""Application configuration.

All configuration comes from environment variables (optionally loaded from the
repository-root ``.env`` file). Secrets are held as ``SecretStr`` so they are
never rendered in ``repr()``, logs or error messages.
"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field, SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy.engine import URL

REPO_ROOT = Path(__file__).resolve().parents[3]

AppEnv = Literal["development", "test", "production"]
LogLevel = Literal["DEBUG", "INFO", "WARNING", "ERROR"]

# Values that must never be used outside local development.
_KNOWN_WEAK_PASSWORDS = frozenset(
    {"postgres", "password", "eoa", "replace-with-a-local-dev-password", "changeme"}
)
_MIN_PRODUCTION_PASSWORD_LENGTH = 16


class Settings(BaseSettings):
    """Validated runtime settings."""

    model_config = SettingsConfigDict(
        env_file=REPO_ROOT / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    app_env: AppEnv = "development"
    log_level: LogLevel = "INFO"
    api_docs_enabled: bool = True

    postgres_host: str = Field(default="127.0.0.1", min_length=1)
    postgres_port: int = Field(default=5432, ge=1, le=65535)
    postgres_user: str = Field(min_length=1)
    postgres_password: SecretStr
    postgres_db: str = Field(min_length=1)
    postgres_test_db: str = Field(default="eoa_test", min_length=1)

    db_pool_size: int = Field(default=5, ge=1, le=50)
    db_statement_timeout_ms: int = Field(default=15_000, ge=100, le=300_000)

    # Scenario loaded by the deterministic simulated operations environment.
    simulation_scenario: Literal["healthy", "orders_web_outage"] = "orders_web_outage"

    @model_validator(mode="after")
    def _enforce_environment_rules(self) -> Settings:
        if self.postgres_db == self.postgres_test_db:
            raise ValueError("POSTGRES_TEST_DB must differ from POSTGRES_DB")
        if self.app_env == "production":
            password = self.postgres_password.get_secret_value()
            if (
                password.lower() in _KNOWN_WEAK_PASSWORDS
                or len(password) < _MIN_PRODUCTION_PASSWORD_LENGTH
            ):
                raise ValueError(
                    "POSTGRES_PASSWORD is too weak for APP_ENV=production "
                    f"(minimum {_MIN_PRODUCTION_PASSWORD_LENGTH} characters, not a default value)"
                )
            # Interactive API docs are never served in production.
            self.api_docs_enabled = False
        return self

    def database_url(self, *, database: str | None = None) -> URL:
        """Build a SQLAlchemy URL. Credentials are escaped by SQLAlchemy, never string-formatted."""
        return URL.create(
            drivername="postgresql+pg8000",
            username=self.postgres_user,
            password=self.postgres_password.get_secret_value(),
            host=self.postgres_host,
            port=self.postgres_port,
            database=database or self.postgres_db,
        )


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return process-wide settings. Raises ``ValidationError`` on invalid configuration."""
    return Settings()
