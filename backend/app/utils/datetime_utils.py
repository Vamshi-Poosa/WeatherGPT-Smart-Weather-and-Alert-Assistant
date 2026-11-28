"""Timezone-aware ISO 8601 date and datetime utilities."""

from __future__ import annotations

from datetime import datetime, timezone

from app.utils.exceptions import ValidationAppError


def utc_now() -> datetime:
    """Return the current UTC timezone-aware datetime."""
    return datetime.now(timezone.utc)


def ensure_utc(dt: datetime) -> datetime:
    """Normalize a datetime to timezone-aware UTC."""
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def parse_iso_datetime(value: str, *, require_timezone: bool = True) -> datetime:
    """Parse an ISO 8601 timestamp string into a timezone-aware datetime."""
    if not isinstance(value, str) or not value.strip():
        raise ValidationAppError("Timestamp must be a non-empty ISO 8601 string.")
    normalized = value.strip()
    if normalized.endswith("Z"):
        normalized = normalized[:-1] + "+00:00"
    try:
        parsed = datetime.fromisoformat(normalized)
    except ValueError as exc:
        raise ValidationAppError(f"Invalid ISO 8601 timestamp: '{value}'.") from exc
    if require_timezone and parsed.tzinfo is None:
        raise ValidationAppError("Timestamp must include a timezone offset.")
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed


def format_iso_datetime(dt: datetime) -> str:
    """Format a datetime as ISO 8601 with timezone."""
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.isoformat()
