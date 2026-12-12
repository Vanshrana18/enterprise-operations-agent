"""Unit tests for defense-in-depth secret redaction."""

from __future__ import annotations

from app.core.redaction import REDACTED, redact_structure, redact_text


def test_redacts_database_dsn_password_while_keeping_host() -> None:
    raw = "connect failed dsn=postgres://orders_app:Pa55w0rd!@inventory-db:5432/inventory"
    cleaned, count = redact_text(raw)
    assert count == 1
    assert "Pa55w0rd!" not in cleaned
    assert f"postgres://orders_app:{REDACTED}@inventory-db:5432/inventory" in cleaned


def test_redacts_bearer_and_platform_api_tokens() -> None:
    raw = "Authorization: Bearer eyJhbGciOiJIUzI1NiJ9.abc.def and key eoa_1234567890abcdefghij"
    cleaned, count = redact_text(raw)
    assert count == 2
    assert "eyJhbGci" not in cleaned
    assert "1234567890abcdefghij" not in cleaned
    assert f"Bearer {REDACTED}" in cleaned
    assert f"eoa_{REDACTED}" in cleaned


def test_redacts_aws_access_key_and_key_value_secrets() -> None:
    raw = "aws=AKIAIOSFODNN7EXAMPLE api_key=sk-live-12345 client_secret: topsecret99"
    cleaned, count = redact_text(raw)
    assert count == 3
    assert "AKIAIOSFODNN7EXAMPLE" not in cleaned
    assert "sk-live-12345" not in cleaned
    assert "topsecret99" not in cleaned


def test_leaves_clean_diagnostic_text_untouched() -> None:
    raw = "java.lang.OutOfMemoryError: Java heap space (active=50, max=50)"
    cleaned, count = redact_text(raw)
    assert count == 0
    assert cleaned == raw


def test_redact_structure_walks_nested_dicts_lists_and_tuples() -> None:
    payload = {
        "entries": [
            {"message": "password=supersecret", "count": 3},
            {"message": "heartbeat ok", "tags": ("ok", "token=abc123")},
        ],
    }
    redacted, count = redact_structure(payload)
    assert count == 2
    assert redacted["entries"][0]["message"] == f"password={REDACTED}"
    assert redacted["entries"][0]["count"] == 3
    assert redacted["entries"][1]["tags"] == ("ok", f"token={REDACTED}")
