"""Database models for AI assistant conversations and message history."""

from datetime import datetime, timezone
import json

from app.models import db


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


class Conversation(db.Model):
    """Represents a private AI tax assistant conversation owned by a user."""

    __tablename__ = "conversations"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    title = db.Column(db.String(120), nullable=False, default="New Tax Conversation")
    created_at = db.Column(db.DateTime(timezone=True), default=_utc_now, nullable=False)
    updated_at = db.Column(
        db.DateTime(timezone=True),
        default=_utc_now,
        onupdate=_utc_now,
        nullable=False,
    )

    user = db.relationship(
        "User",
        backref=db.backref("conversations", lazy="dynamic", cascade="all, delete-orphan"),
    )
    messages = db.relationship(
        "ChatMessage",
        backref="conversation",
        lazy="dynamic",
        cascade="all, delete-orphan",
        order_by="ChatMessage.id.asc()",
    )

    def __repr__(self) -> str:
        return f"<Conversation id={self.id} user_id={self.user_id}>"


class ChatMessage(db.Model):
    """Stores an individual user or assistant message within a conversation."""

    __tablename__ = "chat_messages"
    __table_args__ = (
        db.CheckConstraint("role IN ('user', 'assistant')", name="ck_chat_message_role"),
    )

    id = db.Column(db.Integer, primary_key=True)
    conversation_id = db.Column(
        db.Integer,
        db.ForeignKey("conversations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    role = db.Column(db.String(20), nullable=False)
    content = db.Column(db.Text, nullable=False)
    sources_json = db.Column(db.Text, nullable=True)
    created_at = db.Column(db.DateTime(timezone=True), default=_utc_now, nullable=False)

    @property
    def sources(self) -> list[dict]:
        if not self.sources_json:
            return []
        try:
            data = json.loads(self.sources_json)
            return data if isinstance(data, list) else []
        except (ValueError, TypeError):
            return []

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "role": self.role,
            "content": self.content,
            "sources": self.sources,
            "created_at": self.created_at.strftime("%d %b %Y, %H:%M UTC"),
        }

    def __repr__(self) -> str:
        return f"<ChatMessage id={self.id} conv_id={self.conversation_id} role={self.role!r}>"
