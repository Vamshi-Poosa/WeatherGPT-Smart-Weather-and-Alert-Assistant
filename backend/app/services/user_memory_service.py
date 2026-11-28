"""Secure per-user AI memory file persistence synced with MySQL."""

from __future__ import annotations

import json
import mimetypes
from pathlib import Path
from typing import Any

from flask import current_app
from werkzeug.utils import secure_filename

from app.models import User
from app.utils.datetime_utils import format_iso_datetime, utc_now

DEFAULT_PERMISSIONS: dict[str, bool] = {
    "allow_geolocation": False,
    "allow_email_alerts": True,
    "allow_chat_memory": True,
    "allow_traffic_layer": True,
}


def parse_permissions(raw_json: str | None) -> dict[str, bool]:
    """Parse user permissions JSON merged with safe defaults."""
    merged = dict(DEFAULT_PERMISSIONS)
    if not raw_json:
        return merged
    try:
        parsed = json.loads(raw_json)
        if isinstance(parsed, dict):
            for key in DEFAULT_PERMISSIONS:
                if isinstance(parsed.get(key), bool):
                    merged[key] = parsed[key]
    except ValueError:
        pass
    return merged


def sync_user_memory_file(user: User) -> dict[str, Any]:
    """Write user's custom AI memory and permissions to a secure local JSON file."""
    storage_dir = Path(current_app.config["USER_MEMORY_DIR"]).resolve()
    storage_dir.mkdir(parents=True, exist_ok=True)

    raw_name = f"{user.user_id}_memory.json"
    safe_name = secure_filename(raw_name) or "user_memory.json"
    target_path = (storage_dir / safe_name).resolve()
    if target_path.parent != storage_dir:
        raise ValueError("Resolved user memory path escapes configured directory.")

    mime_type = mimetypes.guess_type(safe_name)[0] or "application/json"
    payload = {
        "user_id": user.user_id,
        "name": user.name,
        "theme": user.theme or "dark",
        "custom_memory": user.custom_memory or "",
        "permissions": parse_permissions(user.permissions_json),
        "updated_at": format_iso_datetime(utc_now()),
    }
    target_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")

    user.memory_file_name = raw_name
    user.memory_secure_filename = safe_name
    user.memory_mime_type = mime_type
    user.memory_file_path = str(target_path)

    return {
        "file_name": raw_name,
        "secure_filename": safe_name,
        "mime_type": mime_type,
        "file_path": str(target_path),
        "file_size_bytes": target_path.stat().st_size,
    }


def load_user_memory_for_chat(user: User | None) -> str:
    """Return user's custom memory for AI recall if memory permission is enabled."""
    if user is None:
        return ""
    perms = parse_permissions(user.permissions_json)
    if not perms.get("allow_chat_memory", True):
        return ""

    if user.custom_memory and user.custom_memory.strip():
        return user.custom_memory.strip()

    if user.memory_file_path:
        try:
            storage_dir = Path(current_app.config["USER_MEMORY_DIR"]).resolve()
            path = Path(user.memory_file_path).resolve()
            if path.parent == storage_dir and path.exists():
                data = json.loads(path.read_text(encoding="utf-8"))
                mem = data.get("custom_memory")
                if isinstance(mem, str):
                    return mem.strip()
        except (OSError, ValueError):
            pass
    return ""


def delete_user_memory_file(user: User) -> None:
    """Remove the user's local memory file when deleting their account."""
    if not user.memory_file_path:
        return
    try:
        storage_dir = Path(current_app.config["USER_MEMORY_DIR"]).resolve()
        path = Path(user.memory_file_path).resolve()
        if path.parent == storage_dir and path.exists():
            path.unlink()
    except OSError:
        pass
