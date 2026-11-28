"""Standardized API response envelope helpers."""

from __future__ import annotations

from typing import Any

from flask import jsonify


def success_response(
    data: Any = None,
    message: str | None = None,
    status_code: int = 200,
):
    """Build a standard API success response."""
    payload: dict[str, Any] = {"success": True}
    if data is not None:
        payload["data"] = data
    if message is not None:
        payload["message"] = message
    return jsonify(payload), status_code


def error_response(code: str, message: str, status_code: int = 400):
    """Build a standard API error response."""
    return (
        jsonify(
            {
                "success": False,
                "error": {
                    "code": code,
                    "message": message,
                },
            }
        ),
        status_code,
    )
