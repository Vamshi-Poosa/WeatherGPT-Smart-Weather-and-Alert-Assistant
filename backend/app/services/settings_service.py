"""User settings, profile, appearance, AI memory, permissions, and account management."""

from __future__ import annotations

import json
from typing import Any

from werkzeug.security import check_password_hash, generate_password_hash

from app.extensions import db
from app.models import AuthToken, ChatSession, User
from app.services import auth_service, chat_storage_service, user_memory_service
from app.utils.datetime_utils import utc_now
from app.utils.exceptions import AuthenticationError, ConflictError, ValidationAppError


def get_user_settings(user: User) -> dict[str, Any]:
    """Return complete settings payload for the authenticated user."""
    file_meta = user_memory_service.sync_user_memory_file(user)
    db.session.commit()
    return {
        "profile": user.to_dict(),
        "theme": user.theme or "dark",
        "custom_memory": user.custom_memory or "",
        "permissions": user_memory_service.parse_permissions(user.permissions_json),
        "memory_file_metadata": file_meta,
    }


def update_profile(user: User, *, name: Any = None, email: Any = None) -> dict[str, Any]:
    """Update authenticated user's display name and/or email."""
    if name is not None:
        if not isinstance(name, str) or len(name.strip()) < 2 or len(name.strip()) > 100:
            raise ValidationAppError("name must be between 2 and 100 characters.")
        user.name = name.strip()

    if email is not None:
        normalized_email = auth_service._normalize_email(email)
        if normalized_email != user.email:
            existing = db.session.query(User).filter_by(email=normalized_email).first()
            if existing is not None and existing.id != user.id:
                raise ConflictError("Another account is already using that email.")
            user.email = normalized_email

    user.updated_at = utc_now()
    user_memory_service.sync_user_memory_file(user)
    db.session.commit()
    return {"profile": user.to_dict()}


def change_password(
    user: User,
    *,
    current_token_id: int | None,
    current_password: Any,
    new_password: Any,
) -> None:
    """Verify current password, update hash, and revoke other active sessions."""
    if not isinstance(current_password, str) or not current_password:
        raise ValidationAppError("current_password is required.")
    if not check_password_hash(user.password_hash, current_password):
        raise AuthenticationError("Current password is incorrect.")

    valid_new = auth_service._validate_password(new_password)
    if current_password == valid_new:
        raise ValidationAppError("New password must be different from your current password.")

    user.password_hash = generate_password_hash(valid_new)
    user.updated_at = utc_now()

    now = utc_now()
    query = db.session.query(AuthToken).filter_by(user_id=user.id, revoked=False)
    if current_token_id is not None:
        query = query.filter(AuthToken.id != current_token_id)
    query.update({"revoked": True, "revoked_at": now})
    db.session.commit()


def update_appearance(user: User, *, theme: Any) -> dict[str, Any]:
    """Persist user's UI theme preference ('dark' or 'light')."""
    if theme not in ("dark", "light"):
        raise ValidationAppError("theme must be 'dark' or 'light'.")
    user.theme = theme
    user.updated_at = utc_now()
    user_memory_service.sync_user_memory_file(user)
    db.session.commit()
    return {"theme": user.theme, "profile": user.to_dict()}


def update_memory_and_permissions(
    user: User,
    *,
    custom_memory: Any = None,
    permissions: Any = None,
) -> dict[str, Any]:
    """Update persistent AI memory and/or permission flags in MySQL and secure JSON file."""
    if custom_memory is not None:
        if not isinstance(custom_memory, str) or len(custom_memory) > 2000:
            raise ValidationAppError("custom_memory must be a string up to 2000 characters.")
        user.custom_memory = custom_memory.strip()

    if permissions is not None:
        if not isinstance(permissions, dict):
            raise ValidationAppError("permissions must be an object.")
        merged = user_memory_service.parse_permissions(user.permissions_json)
        for key in user_memory_service.DEFAULT_PERMISSIONS:
            if key in permissions:
                if not isinstance(permissions[key], bool):
                    raise ValidationAppError(f"Permission '{key}' must be a boolean.")
                merged[key] = permissions[key]
        user.permissions_json = json.dumps(merged)

    user.updated_at = utc_now()
    file_meta = user_memory_service.sync_user_memory_file(user)
    db.session.commit()
    return {
        "custom_memory": user.custom_memory or "",
        "permissions": user_memory_service.parse_permissions(user.permissions_json),
        "memory_file_metadata": file_meta,
    }


def reset_permissions(user: User) -> dict[str, Any]:
    """Reset user's permissions to safe application defaults."""
    user.permissions_json = json.dumps(user_memory_service.DEFAULT_PERMISSIONS)
    user.updated_at = utc_now()
    file_meta = user_memory_service.sync_user_memory_file(user)
    db.session.commit()
    return {
        "permissions": dict(user_memory_service.DEFAULT_PERMISSIONS),
        "memory_file_metadata": file_meta,
    }


def delete_all_user_chats(user: User) -> int:
    """Delete all chat sessions, messages, and local .txt transcripts for this user."""
    sessions = db.session.query(ChatSession).filter_by(user_id=user.user_id).all()
    count = len(sessions)
    for session in sessions:
        chat_storage_service.delete_session_transcript(session)
        db.session.delete(session)
    db.session.commit()
    return count


def delete_user_account(user: User, *, password: Any) -> None:
    """Verify password, delete user's chats, memory file, and account permanently."""
    if not isinstance(password, str) or not password:
        raise ValidationAppError("password confirmation is required to delete your account.")
    if not check_password_hash(user.password_hash, password):
        raise AuthenticationError("Incorrect password. Account was not deleted.")

    delete_all_user_chats(user)
    user_memory_service.delete_user_memory_file(user)
    db.session.delete(user)
    db.session.commit()
