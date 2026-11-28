"""Flask request authentication helpers (HTTP-only cookie + Bearer header)."""

from __future__ import annotations

from functools import wraps
from typing import Callable

from flask import Response, current_app, g, request

from app.models import User
from app.services.auth_service import authenticate_token
from app.utils.exceptions import AuthenticationError


def extract_auth_token() -> str | None:
    """Extract token from Authorization Bearer header or HTTP-only session cookie."""
    header = request.headers.get("Authorization", "").strip()
    if header:
        parts = header.split(None, 1)
        if len(parts) != 2 or parts[0].lower() != "bearer" or not parts[1].strip():
            raise AuthenticationError("Authorization header must use Bearer token format.")
        return parts[1].strip()

    cookie_name = current_app.config.get("AUTH_COOKIE_NAME", "weathergpt_session")
    cookie_token = (request.cookies.get(cookie_name) or "").strip()
    return cookie_token or None


def set_auth_cookie(response: Response, raw_token: str) -> None:
    """Attach the HTTP-only session cookie to an authentication response."""
    response.set_cookie(
        key=current_app.config.get("AUTH_COOKIE_NAME", "weathergpt_session"),
        value=raw_token,
        max_age=int(current_app.config.get("AUTH_TOKEN_TTL_SECONDS", 604800)),
        httponly=True,
        secure=bool(current_app.config.get("AUTH_COOKIE_SECURE", False)),
        samesite=current_app.config.get("AUTH_COOKIE_SAMESITE", "Lax"),
        path="/",
    )


def clear_auth_cookie(response: Response) -> None:
    """Clear the HTTP-only session cookie."""
    response.delete_cookie(
        key=current_app.config.get("AUTH_COOKIE_NAME", "weathergpt_session"),
        path="/",
        httponly=True,
        samesite=current_app.config.get("AUTH_COOKIE_SAMESITE", "Lax"),
    )


def login_required(view: Callable):
    """Require an active registered user with a valid, non-revoked session token."""

    @wraps(view)
    def wrapped(*args, **kwargs):
        token = extract_auth_token()
        if not token:
            raise AuthenticationError("Authentication required.")
        user, token_row = authenticate_token(token)
        g.current_user = user
        g.current_auth_token = token_row
        g.raw_auth_token = token
        return view(*args, **kwargs)

    return wrapped


def get_current_user_optional() -> User | None:
    """Return authenticated user if Bearer/cookie token is present, otherwise None."""
    token = extract_auth_token()
    if not token:
        return None
    user, token_row = authenticate_token(token)
    g.current_user = user
    g.current_auth_token = token_row
    g.raw_auth_token = token
    return user
