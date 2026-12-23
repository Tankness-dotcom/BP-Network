"""
Chat API routes
===============
POST /chat/message        – send a message, get a bot reply
GET  /chat/history        – fetch message history for the current session
POST /chat/identify       – attach a name/email to the session
POST /chat/submit-ticket  – create a ticket inline from chatbot (no CSRF)
"""
import re
import secrets
from datetime import datetime, timezone
from flask import Blueprint, jsonify, request, session

from chatbot.brain import get_response
from chatbot.models import ChatMessage, ChatSession
from database.models import Customer, Plan, Ticket, db
from database.seed import make_ref
from extensions import limiter
from utils_mail import send_ticket_confirmation

chat_bp = Blueprint("chat", __name__, url_prefix="/chat")

SESS_KEY = "bp_chat_id"
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
CHAT_CATEGORIES = ["inquiry", "question", "complaint", "repair", "message"]


def _get_or_create_chat_session() -> ChatSession:
    """Return the ChatSession for this browser session, creating it if needed."""
    sid = session.get(SESS_KEY)
    chat_sess = None
    if sid:
        chat_sess = ChatSession.query.filter_by(session_id=sid).first()

    if chat_sess is None:
        sid = secrets.token_hex(16)
        session[SESS_KEY] = sid
        chat_sess = ChatSession(session_id=sid)
        db.session.add(chat_sess)
        db.session.commit()

    return chat_sess


def _serialise_message(msg: ChatMessage) -> dict:
    return {
        "id":         msg.id,
        "sender":     msg.sender,
        "body":       msg.body,
        "created_at": msg.created_at.strftime("%H:%M"),
    }


@chat_bp.route("/message", methods=["POST"])
@limiter.limit("30 per minute")
def message():
    data = request.get_json(silent=True) or {}
    text = (data.get("message") or "").strip()
    if not text:
        return jsonify({"error": "empty message"}), 400

    chat_sess = _get_or_create_chat_session()
    chat_sess.last_seen = datetime.now(timezone.utc)

    # save user message
    plans = Plan.query.filter_by(active=True).order_by(Plan.price).all()
    response = get_response(text, db_plans=plans)

    user_msg = ChatMessage(
        session_id=chat_sess.id,
        sender="user",
        body=text,
        intent="",
    )
    db.session.add(user_msg)

    bot_msg = ChatMessage(
        session_id=chat_sess.id,
        sender="bot",
        body=response.text,
        intent="",
    )
    db.session.add(bot_msg)
    db.session.commit()

    return jsonify({
        "reply": {
            "text":          response.text,
            "quick_replies": [{"label": qr.label, "payload": qr.payload}
                              for qr in response.quick_replies],
            "action":        response.action,
        },
        "user_msg": _serialise_message(user_msg),
        "bot_msg":  _serialise_message(bot_msg),
    })


@chat_bp.route("/history", methods=["GET"])
def history():
    chat_sess = _get_or_create_chat_session()
    msgs = chat_sess.messages.order_by(ChatMessage.created_at).all()
    return jsonify({"messages": [_serialise_message(m) for m in msgs]})


@chat_bp.route("/identify", methods=["POST"])
def identify():
    data = request.get_json(silent=True) or {}
    chat_sess = _get_or_create_chat_session()
    name  = (data.get("name")  or "").strip()
    email = (data.get("email") or "").strip().lower()
    if name:  chat_sess.visitor_name  = name
    if email: chat_sess.visitor_email = email
    db.session.commit()
    return jsonify({"ok": True})


@chat_bp.route("/submit-ticket", methods=["POST"])
@limiter.limit("3 per minute")
def submit_ticket():
    data     = request.get_json(silent=True) or {}
    name     = (data.get("name")     or "").strip()
    email    = (data.get("email")    or "").strip().lower()
    phone    = (data.get("phone")    or "").strip()
    subject  = (data.get("subject")  or "").strip()
    message  = (data.get("message")  or "").strip()
    category = (data.get("category") or "inquiry").strip()

    errors = []
    if not name:                           errors.append("Name is required.")
    if not EMAIL_RE.match(email):          errors.append("Valid email is required.")
    if not phone:                          errors.append("Phone is required.")
    if not subject:                        errors.append("Subject is required.")
    if not message:                        errors.append("Message is required.")
    if category not in CHAT_CATEGORIES:   category = "inquiry"

    if errors:
        return jsonify({"ok": False, "errors": errors}), 400

    customer = Customer.query.filter(
        db.func.lower(Customer.email) == email
    ).first()

    ticket = Ticket(
        ref=make_ref(),
        customer_id=customer.id if customer else None,
        name=name, email=email,
        phone=phone, address="",
        category=category, subject=subject, message=message,
    )
    db.session.add(ticket)
    db.session.commit()
    send_ticket_confirmation(ticket)
    return jsonify({"ok": True, "ref": ticket.ref})
