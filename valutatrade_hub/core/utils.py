from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any


def normalize_currency_code(code: str) -> str:
    if not isinstance(code, str) or not code.strip():
        raise ValueError("currency_code must be a non-empty string")
    normalized = code.strip().upper()
    if not (2 <= len(normalized) <= 5) or " " in normalized:
        raise ValueError("currency_code must be 2-5 chars without spaces")
    return normalized


def validate_amount(amount: Any) -> float:
    try:
        amount_value = float(amount)
    except (TypeError, ValueError) as exc:
        raise ValueError("'amount' должен быть положительным числом") from exc
    if amount_value <= 0:
        raise ValueError("'amount' должен быть положительным числом")
    return amount_value


def is_fresh(updated_at: str, ttl_seconds: int) -> bool:
    try:
        timestamp = _parse_iso(updated_at)
    except ValueError:
        return False
    return datetime.now(timezone.utc) - timestamp <= timedelta(seconds=ttl_seconds)


def _parse_iso(value: str) -> datetime:
    if value.endswith("Z"):
        value = value.replace("Z", "+00:00")
    parsed = datetime.fromisoformat(value)
    if parsed.tzinfo is None:
        return parsed.replace(tzinfo=timezone.utc)
    return parsed
