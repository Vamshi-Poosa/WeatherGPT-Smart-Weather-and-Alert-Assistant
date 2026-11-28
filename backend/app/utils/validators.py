"""Reusable request and domain validation helpers."""

from __future__ import annotations

import math
from typing import Any

from flask import request

from app.utils.exceptions import InvalidRequestError, ValidationAppError


def parse_coordinate(value: Any, name: str) -> float:
    """Parse a numeric coordinate, rejecting booleans and non-finite values."""
    if isinstance(value, bool) or value is None or value == "":
        raise ValidationAppError(f"{name} must be a valid number.")
    try:
        parsed = float(value)
    except (TypeError, ValueError) as exc:
        raise ValidationAppError(f"{name} must be a valid number.") from exc
    if not math.isfinite(parsed):
        raise ValidationAppError(f"{name} must be a finite number.")
    return parsed


def validate_coordinates(lat: Any, lon: Any) -> tuple[float, float]:
    """Validate latitude (-90..90) and longitude (-180..180)."""
    latitude = parse_coordinate(lat, "latitude")
    longitude = parse_coordinate(lon, "longitude")
    if latitude < -90.0 or latitude > 90.0:
        raise ValidationAppError("latitude must be between -90 and 90.")
    if longitude < -180.0 or longitude > 180.0:
        raise ValidationAppError("longitude must be between -180 and 180.")
    return latitude, longitude


def parse_int_param(
    value: Any,
    name: str,
    *,
    default: int,
    min_value: int | None = None,
    max_value: int | None = None,
) -> int:
    """Parse an integer query or body parameter within optional bounds."""
    if value is None or value == "":
        return default
    if isinstance(value, bool):
        raise ValidationAppError(f"{name} must be an integer.")
    try:
        parsed = int(value)
    except (TypeError, ValueError) as exc:
        raise ValidationAppError(f"{name} must be an integer.") from exc
    if min_value is not None and parsed < min_value:
        raise ValidationAppError(f"{name} must be at least {min_value}.")
    if max_value is not None and parsed > max_value:
        raise ValidationAppError(f"{name} must be at most {max_value}.")
    return parsed


def get_json_body() -> dict[str, Any]:
    """Safely extract a JSON object body from the current Flask request."""
    data = request.get_json(silent=True)
    if data is None:
        raise InvalidRequestError("Request body must be valid JSON.")
    if not isinstance(data, dict):
        raise InvalidRequestError("JSON body must be an object.")
    return data
