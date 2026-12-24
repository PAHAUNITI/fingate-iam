from __future__ import annotations

from collections.abc import Mapping

SENSITIVE_KEYWORDS: tuple[str, ...] = (
    "password",
    "pass",
    "pwd",
    "token",
    "authorization",
    "bearer",
    "secret",
    "api_key",
    "apikey",
    "private_key",
    "recovery_code",
    "totp_code",
    "card_number",
    "pan",
    "cvv",
    "cvc",
    "exp_date",
    "passport",
    "snils",
    "inn",
    "ssn",
)

REDACTED_VALUE = "[REDACTED]"


def _is_sensitive_key(key: str) -> bool:
    lowered = key.lower()
    return any(marker in lowered for marker in SENSITIVE_KEYWORDS)


def _sanitize_value(value: object) -> object:
    if isinstance(value, Mapping):
        str_map = {str(k): v for k, v in value.items()}
        return sanitize_dict(str_map)
    if isinstance(value, list):
        return [_sanitize_value(item) for item in value]
    return value


def sanitize_dict(payload: Mapping[str, object]) -> dict[str, object]:
    """Recursively redact sensitive keys from dictionaries and nested lists."""
    sanitized: dict[str, object] = {}
    for key, value in payload.items():
        key_str = str(key)
        if _is_sensitive_key(key_str):
            sanitized[key_str] = REDACTED_VALUE
        else:
            sanitized[key_str] = _sanitize_value(value)
    return sanitized
