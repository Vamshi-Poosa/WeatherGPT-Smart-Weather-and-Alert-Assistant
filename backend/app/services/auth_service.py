"""Authentication service for OTP registration, login, token validation, logout, and password reset."""

from __future__ import annotations

import hashlib
import logging
import re
import secrets
from datetime import timedelta
from typing import Any

from flask import current_app
from werkzeug.security import check_password_hash, generate_password_hash

from app.extensions import db
from app.models import AuthToken, EmailOtpToken, PasswordResetToken, User
from app.services import email_service
from app.utils.datetime_utils import ensure_utc, format_iso_datetime, utc_now
from app.utils.exceptions import (
    AuthenticationError,
    ConflictError,
    EmailNotVerifiedError,
    ValidationAppError,
)

logger = logging.getLogger(__name__)
EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def _hash_token(raw_token: str) -> str:
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def _normalize_email(email: Any) -> str:
    if not isinstance(email, str) or not email.strip():
        raise ValidationAppError("email must be a non-empty string.")
    cleaned = email.strip().lower()
    if len(cleaned) > 255 or not EMAIL_PATTERN.match(cleaned):
        raise ValidationAppError("email must be a valid email address.")
    return cleaned


def _validate_password(password: Any) -> str:
    if not isinstance(password, str) or len(password) < 8:
        raise ValidationAppError("password must be at least 8 characters long.")
    if len(password) > 128:
        raise ValidationAppError("password must not exceed 128 characters.")
    return password


def _issue_token_for_user(user: User) -> tuple[str, AuthToken]:
    ttl_seconds = max(300, int(current_app.config.get("AUTH_TOKEN_TTL_SECONDS", 604800)))
    raw_token = secrets.token_urlsafe(48)
    expires_at = utc_now() + timedelta(seconds=ttl_seconds)

    token_row = AuthToken(
        user_id=user.id,
        token_hash=_hash_token(raw_token),
        expires_at=expires_at,
        revoked=False,
    )
    db.session.add(token_row)
    db.session.flush()
    return raw_token, token_row


def _create_and_send_otp(user: User, purpose: str = "REGISTER") -> dict[str, Any]:
    (
        db.session.query(EmailOtpToken)
        .filter_by(user_id=user.id, purpose=purpose, used=False)
        .update({"used": True})
    )
    otp_code = f"{secrets.randbelow(1000000):06d}"
    otp_row = EmailOtpToken(
        user_id=user.id,
        purpose=purpose,
        code_hash=_hash_token(otp_code),
        expires_at=utc_now() + timedelta(minutes=10),
        used=False,
    )
    db.session.add(otp_row)
    db.session.commit()

    email_result = email_service.send_otp_email(
        to_email=user.email,
        name=user.name,
        otp_code=otp_code,
    )
    sent = bool(email_result.get("sent"))
    payload: dict[str, Any] = {
        "user": user.to_dict(),
        "requires_otp": True,
        "email_sent": sent,
    }
    # In local dev without SMTP configured, log and surface dev_otp so developer testing works
    if not sent and current_app.config.get("FLASK_ENV") == "development" and not current_app.config.get("TESTING"):
        logger.warning("DEV OTP for %s: %s (configure SMTP_* in backend/.env for email delivery)", user.email, otp_code)
        payload["dev_otp"] = otp_code
    return payload


def register_user(*, name: Any, email: Any, password: Any) -> dict[str, Any]:
    """Create (or update unverified) user account and send a 6-digit verification OTP."""
    if not isinstance(name, str) or len(name.strip()) < 2 or len(name.strip()) > 100:
        raise ValidationAppError("name must be between 2 and 100 characters.")
    cleaned_name = name.strip()
    normalized_email = _normalize_email(email)
    valid_password = _validate_password(password)

    existing = db.session.query(User).filter_by(email=normalized_email).first()
    if existing is not None:
        if existing.is_verified:
            raise ConflictError("An account with this email already exists.")
        existing.name = cleaned_name
        existing.password_hash = generate_password_hash(valid_password)
        existing.is_active = True
        existing.updated_at = utc_now()
        user = existing
    else:
        user = User(
            name=cleaned_name,
            email=normalized_email,
            password_hash=generate_password_hash(valid_password),
            is_active=True,
            is_verified=False,
        )
        db.session.add(user)
        db.session.flush()

    return _create_and_send_otp(user, purpose="REGISTER")


def resend_registration_otp(*, email: Any) -> dict[str, Any]:
    """Resend a fresh 6-digit OTP to an unverified user account."""
    normalized_email = _normalize_email(email)
    user = db.session.query(User).filter_by(email=normalized_email, is_active=True).first()
    if user is None:
        raise AuthenticationError("No account found for this email. Please register first.")
    if user.is_verified:
        raise ConflictError("This email is already verified. Please log in.")
    return _create_and_send_otp(user, purpose="REGISTER")


def verify_registration_otp(*, email: Any, code: Any) -> dict[str, Any]:
    """Verify a 6-digit OTP, mark the user verified, send welcome email, and issue session."""
    normalized_email = _normalize_email(email)
    if not isinstance(code, str) or not code.strip():
        raise ValidationAppError("OTP code is required.")

    user = db.session.query(User).filter_by(email=normalized_email, is_active=True).first()
    if user is None:
        raise AuthenticationError("Invalid email or verification code.")

    otp_row = (
        db.session.query(EmailOtpToken)
        .filter_by(
            user_id=user.id,
            purpose="REGISTER",
            code_hash=_hash_token(code.strip()),
            used=False,
        )
        .first()
    )
    if otp_row is None or ensure_utc(otp_row.expires_at) <= utc_now():
        raise AuthenticationError("Invalid or expired verification code.")

    otp_row.used = True
    user.is_verified = True
    user.updated_at = utc_now()

    raw_token, token_row = _issue_token_for_user(user)
    db.session.commit()

    welcome_result = email_service.send_welcome_email(to_email=user.email, name=user.name)
    return {
        "user": user.to_dict(),
        "access_token": raw_token,
        "token_type": "Bearer",
        "expires_at": format_iso_datetime(token_row.expires_at),
        "welcome_email_sent": bool(welcome_result.get("sent")),
    }


def login_user(*, email: Any, password: Any) -> dict[str, Any]:
    """Verify credentials and verified status, then issue a new bearer token."""
    normalized_email = _normalize_email(email)
    if not isinstance(password, str) or not password:
        raise ValidationAppError("password is required.")

    user = db.session.query(User).filter_by(email=normalized_email).first()
    if user is None or not user.is_active or not check_password_hash(user.password_hash, password):
        raise AuthenticationError("Invalid email or password.")

    if not user.is_verified:
        raise EmailNotVerifiedError(
            "Please verify your email with the 6-digit OTP code before logging in."
        )

    raw_token, token_row = _issue_token_for_user(user)
    db.session.commit()

    return {
        "user": user.to_dict(),
        "access_token": raw_token,
        "token_type": "Bearer",
        "expires_at": format_iso_datetime(token_row.expires_at),
    }


def authenticate_token(raw_token: str) -> tuple[User, AuthToken]:
    """Validate a raw token against non-revoked DB sessions and active verified users."""
    if not isinstance(raw_token, str) or not raw_token.strip():
        raise AuthenticationError("Authentication token is required.")

    token_row = (
        db.session.query(AuthToken)
        .filter_by(token_hash=_hash_token(raw_token.strip()), revoked=False)
        .first()
    )
    if token_row is None or ensure_utc(token_row.expires_at) <= utc_now():
        raise AuthenticationError("Invalid or expired authentication token.")

    user = token_row.user
    if user is None or not user.is_active or not user.is_verified:
        raise AuthenticationError("User account is inactive, unverified, or unavailable.")
    return user, token_row


def logout_user(raw_token: str) -> None:
    """Revoke the current bearer token immediately."""
    _, token_row = authenticate_token(raw_token)
    token_row.revoked = True
    token_row.revoked_at = utc_now()
    db.session.commit()


def request_password_reset(*, email: Any) -> dict[str, Any]:
    """Create a 15-minute reset code for verified users and email it when SMTP is set."""
    normalized_email = _normalize_email(email)
    user = db.session.query(User).filter_by(email=normalized_email, is_active=True).first()
    if user is None or not user.is_verified:
        return {"email_sent": False}

    (
        db.session.query(PasswordResetToken)
        .filter_by(user_id=user.id, used=False)
        .update({"used": True})
    )

    reset_code = f"{secrets.randbelow(1000000):06d}"
    reset_row = PasswordResetToken(
        user_id=user.id,
        token_hash=_hash_token(reset_code),
        expires_at=utc_now() + timedelta(minutes=15),
        used=False,
    )
    db.session.add(reset_row)
    db.session.commit()

    email_result = email_service.send_password_reset_email(
        to_email=user.email,
        name=user.name,
        reset_code=reset_code,
    )
    sent = bool(email_result.get("sent"))
    payload: dict[str, Any] = {"email_sent": sent}
    if not sent and current_app.config.get("FLASK_ENV") == "development" and not current_app.config.get("TESTING"):
        logger.warning("DEV RESET CODE for %s: %s", user.email, reset_code)
        payload["dev_code"] = reset_code
    return payload


def reset_password(*, email: Any, code: Any, new_password: Any) -> None:
    """Verify a password reset code, update password hash, and revoke active sessions."""
    normalized_email = _normalize_email(email)
    if not isinstance(code, str) or not code.strip():
        raise ValidationAppError("Reset code is required.")
    valid_password = _validate_password(new_password)

    user = db.session.query(User).filter_by(email=normalized_email, is_active=True).first()
    if user is None:
        raise AuthenticationError("Invalid email or reset code.")

    token_row = (
        db.session.query(PasswordResetToken)
        .filter_by(
            user_id=user.id,
            token_hash=_hash_token(code.strip()),
            used=False,
        )
        .first()
    )
    if token_row is None or ensure_utc(token_row.expires_at) <= utc_now():
        raise AuthenticationError("Invalid or expired password reset code.")

    user.password_hash = generate_password_hash(valid_password)
    user.updated_at = utc_now()
    token_row.used = True

    now = utc_now()
    (
        db.session.query(AuthToken)
        .filter_by(user_id=user.id, revoked=False)
        .update({"revoked": True, "revoked_at": now})
    )
    db.session.commit()
