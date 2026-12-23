"""
Chat session and message storage.
Stored in the same SQLite database as the rest of the app.
"""
from datetime import datetime, timezone
from database.models import db


def utcnow():
    return datetime.now(timezone.utc)


class ChatSession(db.Model):
    __tablename__ = "chat_sessions"

    id         = db.Column(db.Integer, primary_key=True)
    session_id = db.Column(db.String(64), unique=True, nullable=False, index=True)
    started_at = db.Column(db.DateTime, nullable=False, default=utcnow)
    last_seen  = db.Column(db.DateTime, nullable=False, default=utcnow)
    # optional — filled when customer identifies themselves
    visitor_name  = db.Column(db.String(120), nullable=False, default="")
    visitor_email = db.Column(db.String(255), nullable=False, default="")

    messages = db.relationship(
        "ChatMessage", backref="session", lazy="dynamic",
        order_by="ChatMessage.created_at", cascade="all, delete-orphan"
    )

    @property
    def message_count(self):
        return self.messages.count()

    @property
    def preview(self):
        last = self.messages.order_by(
            ChatMessage.created_at.desc()
        ).first()
        return last.body[:80] if last else ""


class ChatMessage(db.Model):
    __tablename__ = "chat_messages"

    id         = db.Column(db.Integer, primary_key=True)
    session_id = db.Column(db.Integer, db.ForeignKey("chat_sessions.id"),
                           nullable=False, index=True)
    sender     = db.Column(db.String(10), nullable=False)  # "user" | "bot"
    body       = db.Column(db.Text, nullable=False)
    intent     = db.Column(db.String(40), nullable=False, default="")
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)
