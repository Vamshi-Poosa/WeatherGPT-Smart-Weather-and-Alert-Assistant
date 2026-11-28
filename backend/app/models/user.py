"""User and bearer authentication token models."""

from __future__ import annotations

import uuid

from app.extensions import db
from app.utils.datetime_utils import format_iso_datetime, utc_now

BIGINT_PK = db.BigInteger().with_variant(db.Integer, "sqlite")


class User(db.Model):
    """Registered WeatherGPT user account."""

    __tablename__ = "users"

    id = db.Column(BIGINT_PK, primary_key=True, autoincrement=True)
    user_id = db.Column(
        db.String(64),
        unique=True,
        nullable=False,
        index=True,
        default=lambda: f"usr_{uuid.uuid4().hex[:12]}",
    )
    name = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(255), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(255), nullable=False)
    is_active = db.Column(db.Boolean, nullable=False, default=True)
    is_verified = db.Column(db.Boolean, nullable=False, default=False)
    theme = db.Column(db.String(20), nullable=False, default="dark")
    custom_memory = db.Column(db.Text, nullable=True)
    permissions_json = db.Column(db.Text, nullable=True)
    memory_file_name = db.Column(db.String(255), nullable=True)
    memory_secure_filename = db.Column(db.String(255), nullable=True)
    memory_mime_type = db.Column(db.String(100), nullable=False, default="application/json")
    memory_file_path = db.Column(db.String(500), nullable=True)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utc_now)
    updated_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=utc_now,
        onupdate=utc_now,
    )

    tokens = db.relationship(
        "AuthToken",
        back_populates="user",
        cascade="all, delete-orphan",
    )

    def to_dict(self) -> dict:
        return {
            "user_id": self.user_id,
            "name": self.name,
            "email": self.email,
            "is_verified": bool(self.is_verified),
            "theme": self.theme or "dark",
            "created_at": format_iso_datetime(self.created_at),
        }


class AuthToken(db.Model):
    """Revocable bearer token session stored as SHA-256 hash."""

    __tablename__ = "auth_tokens"

    id = db.Column(BIGINT_PK, primary_key=True, autoincrement=True)
    user_id = db.Column(
        BIGINT_PK,
        db.ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    token_hash = db.Column(db.String(64), unique=True, nullable=False, index=True)
    expires_at = db.Column(db.DateTime(timezone=True), nullable=False)
    revoked = db.Column(db.Boolean, nullable=False, default=False)
    revoked_at = db.Column(db.DateTime(timezone=True), nullable=True)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utc_now)

    user = db.relationship("User", back_populates="tokens")


class PasswordResetToken(db.Model):
    """Short-lived password reset verification code stored hashed."""

    __tablename__ = "password_reset_tokens"

    id = db.Column(BIGINT_PK, primary_key=True, autoincrement=True)
    user_id = db.Column(
        BIGINT_PK,
        db.ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    token_hash = db.Column(db.String(64), unique=True, nullable=False, index=True)
    expires_at = db.Column(db.DateTime(timezone=True), nullable=False)
    used = db.Column(db.Boolean, nullable=False, default=False)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utc_now)

    user = db.relationship("User")


class EmailOtpToken(db.Model):
    """Short-lived 6-digit email OTP verification code stored hashed."""

    __tablename__ = "email_otp_tokens"

    id = db.Column(BIGINT_PK, primary_key=True, autoincrement=True)
    user_id = db.Column(
        BIGINT_PK,
        db.ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    purpose = db.Column(db.String(30), nullable=False, default="REGISTER")
    code_hash = db.Column(db.String(64), nullable=False, index=True)
    expires_at = db.Column(db.DateTime(timezone=True), nullable=False)
    used = db.Column(db.Boolean, nullable=False, default=False)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utc_now)

    user = db.relationship("User")
