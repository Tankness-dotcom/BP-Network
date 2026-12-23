from datetime import datetime, timezone
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import check_password_hash, generate_password_hash

db = SQLAlchemy()

TICKET_STATUSES   = ["open", "in progress", "resolved", "closed"]
TICKET_CATEGORIES = ["inquiry", "question", "complaint", "repair", "message"]


def utcnow():
    return datetime.now(timezone.utc)


class User(db.Model):
    __tablename__ = "users"
    id            = db.Column(db.Integer, primary_key=True)
    name          = db.Column(db.String(120), nullable=False)
    email         = db.Column(db.String(255), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(255), nullable=False)
    # staff | admin | super_admin
    role          = db.Column(db.String(20), nullable=False, default="staff")
    active        = db.Column(db.Boolean, nullable=False, default=True)
    created_at    = db.Column(db.DateTime, nullable=False, default=utcnow)

    replies = db.relationship("TicketReply", backref="author", lazy="dynamic")

    def set_password(self, pw):
        self.password_hash = generate_password_hash(pw)

    def check_password(self, pw):
        return check_password_hash(self.password_hash, pw)

    # Flask-Login interface
    def get_id(self):        return str(self.id)
    is_authenticated = True
    is_anonymous     = False

    @property
    def is_active(self): return self.active


class Plan(db.Model):
    __tablename__ = "plans"
    id          = db.Column(db.Integer, primary_key=True)
    name        = db.Column(db.String(120), unique=True, nullable=False)
    speed       = db.Column(db.String(60),  nullable=False)
    price       = db.Column(db.Float,       nullable=False, default=0.0)
    description = db.Column(db.Text,        nullable=False, default="")
    active      = db.Column(db.Boolean,     nullable=False, default=True)
    customers   = db.relationship("Customer", backref="plan", lazy="dynamic")

    @property
    def subscriber_count(self): return self.customers.count()


class Customer(db.Model):
    __tablename__ = "customers"
    id         = db.Column(db.Integer, primary_key=True)
    name       = db.Column(db.String(120), nullable=False)
    email      = db.Column(db.String(255), unique=True, nullable=False, index=True)
    phone      = db.Column(db.String(40),  nullable=False, default="")
    address    = db.Column(db.String(255), nullable=False, default="")
    plan_id    = db.Column(db.Integer, db.ForeignKey("plans.id"), nullable=True)
    notes      = db.Column(db.Text,    nullable=False, default="")
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)
    tickets    = db.relationship("Ticket", backref="customer", lazy="dynamic")


class Ticket(db.Model):
    __tablename__ = "tickets"
    id          = db.Column(db.Integer, primary_key=True)
    ref         = db.Column(db.String(20), unique=True, nullable=False, index=True)
    customer_id = db.Column(db.Integer, db.ForeignKey("customers.id"), nullable=True)
    assigned_to = db.Column(db.Integer, db.ForeignKey("users.id"),     nullable=True)
    name        = db.Column(db.String(120), nullable=False)
    email       = db.Column(db.String(255), nullable=False, index=True)
    phone       = db.Column(db.String(40),  nullable=False, default="")
    address     = db.Column(db.String(255), nullable=False, default="")
    category    = db.Column(db.String(20),  nullable=False)
    subject     = db.Column(db.String(200), nullable=False)
    message     = db.Column(db.Text,        nullable=False)
    status      = db.Column(db.String(20),  nullable=False, default="open")
    created_at  = db.Column(db.DateTime,    nullable=False, default=utcnow)
    updated_at  = db.Column(db.DateTime,    nullable=False, default=utcnow, onupdate=utcnow)
    replies     = db.relationship(
        "TicketReply", backref="ticket", lazy="dynamic",
        order_by="TicketReply.created_at", cascade="all, delete-orphan"
    )
    attachments = db.relationship(
        "TicketAttachment", backref="ticket", lazy="dynamic",
        cascade="all, delete-orphan"
    )
    assignee    = db.relationship("User", foreign_keys=[assigned_to])


class TicketReply(db.Model):
    __tablename__ = "ticket_replies"
    id          = db.Column(db.Integer, primary_key=True)
    ticket_id   = db.Column(db.Integer, db.ForeignKey("tickets.id"),  nullable=False, index=True)
    author_id   = db.Column(db.Integer, db.ForeignKey("users.id"),    nullable=True)
    author_name = db.Column(db.String(120), nullable=False, default="BP Network Staff")
    body        = db.Column(db.Text,    nullable=False)
    created_at  = db.Column(db.DateTime, nullable=False, default=utcnow)


class TicketAttachment(db.Model):
    __tablename__ = "ticket_attachments"
    id            = db.Column(db.Integer, primary_key=True)
    ticket_id     = db.Column(db.Integer, db.ForeignKey("tickets.id"), nullable=False, index=True)
    filename      = db.Column(db.String(255), nullable=False)   # stored name (uuid prefix)
    original_name = db.Column(db.String(255), nullable=False)
    mime_type     = db.Column(db.String(100), nullable=False, default="")
    uploaded_at   = db.Column(db.DateTime, nullable=False, default=utcnow)


class AuditLog(db.Model):
    __tablename__ = "audit_logs"
    id          = db.Column(db.Integer, primary_key=True)
    user_id     = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=True)
    user_name   = db.Column(db.String(120), nullable=False, default="")
    action      = db.Column(db.String(100), nullable=False)
    target_type = db.Column(db.String(60),  nullable=False, default="")
    target_id   = db.Column(db.Integer,     nullable=True)
    detail      = db.Column(db.Text,        nullable=False, default="")
    ip          = db.Column(db.String(60),  nullable=False, default="")
    created_at  = db.Column(db.DateTime,    nullable=False, default=utcnow, index=True)


def log_action(action, target_type="", target_id=None, detail=""):
    """Record an audit log entry. Requires an active request context."""
    from flask import request
    from flask_login import current_user
    user_id   = current_user.id   if current_user.is_authenticated else None
    user_name = current_user.name if current_user.is_authenticated else "anonymous"
    ip        = (request.headers.get("X-Forwarded-For") or request.remote_addr or "")
    entry = AuditLog(
        user_id=user_id,
        user_name=user_name,
        action=action,
        target_type=target_type,
        target_id=target_id,
        detail=detail,
        ip=ip,
    )
    db.session.add(entry)
    # commit is deferred to the caller so it can batch with other work
