"""Chat session and message persistence models."""

from __future__ import annotations

from app.extensions import db
from app.utils.datetime_utils import format_iso_datetime, utc_now

BIGINT_PK = db.BigInteger().with_variant(db.Integer, "sqlite")


class ChatSession(db.Model):
    """Represents a conversational session and its local transcript file metadata."""

    __tablename__ = "chat_sessions"

    id = db.Column(BIGINT_PK, primary_key=True, autoincrement=True)
    session_id = db.Column(db.String(100), unique=True, nullable=False, index=True)
    user_id = db.Column(db.String(100), nullable=True, index=True)
    file_name = db.Column(db.String(255), nullable=True)
    secure_filename = db.Column(db.String(255), nullable=True)
    mime_type = db.Column(db.String(100), nullable=False, default="text/plain")
    file_path = db.Column(db.String(500), nullable=True)
    file_size_bytes = db.Column(db.Integer, nullable=True)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utc_now)
    updated_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=utc_now,
        onupdate=utc_now,
    )

    messages = db.relationship(
        "ChatMessage",
        back_populates="session",
        cascade="all, delete-orphan",
        order_by="ChatMessage.created_at, ChatMessage.id",
    )

    def to_metadata_dict(self) -> dict:
        return {
            "session_id": self.session_id,
            "user_id": self.user_id,
            "file_name": self.file_name,
            "secure_filename": self.secure_filename,
            "mime_type": self.mime_type,
            "file_path": self.file_path,
            "file_size_bytes": self.file_size_bytes,
        }


class ChatMessage(db.Model):
    """Represents a single user or assistant message within a session."""

    __tablename__ = "chat_messages"
    __table_args__ = (
        db.Index("ix_chat_messages_session_created", "session_id", "created_at"),
    )

    id = db.Column(BIGINT_PK, primary_key=True, autoincrement=True)
    session_id = db.Column(
        BIGINT_PK,
        db.ForeignKey("chat_sessions.id", ondelete="CASCADE"),
        nullable=False,
    )
    role = db.Column(db.String(20), nullable=False)
    content = db.Column(db.Text, nullable=False)
    intent = db.Column(db.String(100), nullable=True)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utc_now)

    session = db.relationship("ChatSession", back_populates="messages")

    def to_dict(self) -> dict:
        return {
            "message_id": f"msg_{self.id}",
            "role": self.role,
            "content": self.content,
            "created_at": format_iso_datetime(self.created_at),
        }
