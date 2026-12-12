"""Secret redaction for tool outputs, evidence and anything that may reach a prompt or trace.

Redaction is pattern-based and therefore best-effort: it is a defence-in-depth layer,
not a substitute for keeping secrets out of telemetry at the source.
"""

from __future__ import annotations

import re
from typing import Any

REDACTED = "[REDACTED]"

_PATTERNS: tuple[tuple[re.Pattern[str], str], ...] = (
    # Credentials embedded in URLs / DSNs: scheme://user:password@host
    (re.compile(r"(?i)\b([a-z][a-z0-9+.-]*://[^\s:/@]+:)[^\s@]+(@)"), rf"\1{REDACTED}\2"),
    # HTTP bearer credentials
    (re.compile(r"(?i)\bbearer\s+[a-z0-9._~+/-]+=*"), f"Bearer {REDACTED}"),
    # This platform's own API tokens
    (re.compile(r"\beoa_[A-Za-z0-9_-]{16,}"), f"eoa_{REDACTED}"),
    # AWS access key IDs
    (re.compile(r"\bAKIA[0-9A-Z]{16}\b"), REDACTED),
    # key=value / key: value pairs with sensitive key names
    (
        re.compile(
            r"(?i)\b(password|passwd|pwd|secret|client_secret|token|api[_-]?key)(\s*[=:]\s*)[^\s,;]+"
        ),
        rf"\1\2{REDACTED}",
    ),
)


def redact_text(text: str) -> tuple[str, int]:
    """Return ``text`` with secrets masked, and the number of replacements made."""
    total = 0
    for pattern, replacement in _PATTERNS:
        text, count = pattern.subn(replacement, text)
        total += count
    return text, total


def redact_structure(value: Any) -> tuple[Any, int]:
    """Recursively redact every string in a JSON-like structure (dict/list/tuple/str)."""
    if isinstance(value, str):
        return redact_text(value)
    if isinstance(value, dict):
        total = 0
        out: dict[Any, Any] = {}
        for key, item in value.items():
            out[key], count = redact_structure(item)
            total += count
        return out, total
    if isinstance(value, list | tuple):
        total = 0
        items = []
        for item in value:
            redacted, count = redact_structure(item)
            items.append(redacted)
            total += count
        return (items if isinstance(value, list) else tuple(items)), total
    return value, 0
