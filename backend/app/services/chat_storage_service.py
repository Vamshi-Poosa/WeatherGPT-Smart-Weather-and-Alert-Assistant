"""Local .txt chat transcript storage and file metadata management."""

from __future__ import annotations

import hashlib
import mimetypes
from pathlib import Path

from flask import current_app
from werkzeug.utils import secure_filename

from app.models import ChatSession
from app.utils.datetime_utils import format_iso_datetime, utc_now


def _resolve_safe_filename(session_id: str) -> tuple[str, str]:
    """Return (original_filename, secure_filename) guaranteed to end with .txt."""
    raw_filename = f"{session_id}.txt"
    safe = secure_filename(raw_filename)
    if not safe or not safe.endswith(".txt") or safe == ".txt":
        digest = hashlib.sha256(session_id.encode("utf-8")).hexdigest()[:12]
        safe = f"chat_{digest}.txt"
    elif safe != raw_filename:
        stem = safe[:-4]
        digest = hashlib.sha256(session_id.encode("utf-8")).hexdigest()[:6]
        safe = f"{stem}_{digest}.txt"
    return raw_filename, safe


def sync_session_transcript(session: ChatSession) -> None:
    """Write the session's chronological messages to a local .txt file and update DB metadata."""
    storage_dir = Path(current_app.config["CHAT_STORAGE_DIR"]).resolve()
    storage_dir.mkdir(parents=True, exist_ok=True)

    raw_filename, safe_name = _resolve_safe_filename(session.session_id)
    target_path = (storage_dir / safe_name).resolve()
    if target_path.parent != storage_dir:
        raise ValueError("Resolved transcript path escapes configured storage directory.")

    mime_type = mimetypes.guess_type(safe_name)[0] or "text/plain"
    lines = [
        f"Session ID: {session.session_id}",
        f"User ID: {session.user_id or 'anonymous'}",
        f"File Name: {raw_filename}",
        f"Secure Filename: {safe_name}",
        f"MIME Type: {mime_type}",
        f"Updated At: {format_iso_datetime(utc_now())}",
        "-" * 60,
    ]
    for msg in session.messages:
        ts = format_iso_datetime(msg.created_at)
        intent_tag = f" [{msg.intent}]" if msg.intent else ""
        lines.append(f"[{ts}] {msg.role.upper()}{intent_tag}: {msg.content}")

    content = "\n".join(lines) + "\n"
    target_path.write_text(content, encoding="utf-8")

    session.file_name = raw_filename
    session.secure_filename = safe_name
    session.mime_type = mime_type
    session.file_path = str(target_path)
    session.file_size_bytes = target_path.stat().st_size


def delete_session_transcript(session: ChatSession) -> None:
    """Remove the local .txt transcript file for a session if it exists."""
    if not session.file_path:
        return
    try:
        storage_dir = Path(current_app.config["CHAT_STORAGE_DIR"]).resolve()
        target_path = Path(session.file_path).resolve()
        if target_path.parent == storage_dir and target_path.exists():
            target_path.unlink()
    except OSError:
        pass
