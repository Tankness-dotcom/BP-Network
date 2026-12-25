import csv
import io
import os
import re
import uuid
from datetime import datetime, timedelta, timezone
from functools import wraps
from flask import (Blueprint, Response, abort, flash, jsonify, redirect,
                   render_template, request, url_for, current_app)
from flask_login import current_user, login_required
from database.models import (AuditLog, Customer, Plan, Ticket, TicketAttachment,
                              TicketReply, TICKET_STATUSES, TICKET_CATEGORIES,
                              User, db, log_action)
from chatbot.models import ChatSession, ChatMessage
from database.seed import make_ref
from utils_mail import send_ticket_reply_notification

admin_bp = Blueprint("admin", __name__, url_prefix="/admin")
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")

ALLOWED_EXT   = {"jpg", "jpeg", "png", "gif", "pdf"}
MAX_FILE_SIZE = 5 * 1024 * 1024   # 5 MB
MAX_FILES     = 3


# ── role helpers ────────────────────────────────────────────────────────────

def admin_required(f):
    @wraps(f)
    @login_required
    def wrapped(*a, **kw):
        if current_user.role not in ("admin", "super_admin"):
            abort(403)
        return f(*a, **kw)
    return wrapped


def super_required(f):
    @wraps(f)
    @login_required
    def wrapped(*a, **kw):
        if current_user.role != "super_admin":
            abort(403)
        return f(*a, **kw)
    return wrapped


# ── dashboard ───────────────────────────────────────────────────────────────

@admin_bp.route("/dashboard")
@login_required
def dashboard_redirect():
    return redirect(url_for("admin.dashboard"))


@admin_bp.route("/")
@login_required
def dashboard():
    period = request.args.get("period", "all")
    now    = datetime.now(timezone.utc)
    if period == "today":
        since = now.replace(hour=0, minute=0, second=0, microsecond=0)
    elif period == "week":
        since = now - timedelta(days=now.weekday())
        since = since.replace(hour=0, minute=0, second=0, microsecond=0)
    elif period == "month":
        since = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    else:
        since = None

    def tq(q):
        if since:
            q = q.filter(Ticket.created_at >= since)
        return q

    total_customers = Customer.query.count()
    total_tickets   = tq(Ticket.query).count()
    open_tickets    = tq(Ticket.query.filter_by(status="open")).count()
    in_progress     = tq(Ticket.query.filter_by(status="in progress")).count()
    resolved        = tq(Ticket.query.filter_by(status="resolved")).count()
    closed          = tq(Ticket.query.filter_by(status="closed")).count()
    total_plans     = Plan.query.filter_by(active=True).count()
    total_users     = User.query.count()

    my_tickets = Ticket.query.filter(
        Ticket.assigned_to == current_user.id,
        Ticket.status.in_(["open", "in progress"]),
    ).count()

    cat_counts = {}
    for cat in TICKET_CATEGORIES:
        cat_counts[cat] = tq(Ticket.query.filter_by(category=cat)).count()

    plans = Plan.query.filter_by(active=True).order_by(Plan.price).all()
    recent_tickets = (Ticket.query
                      .order_by(Ticket.created_at.desc()).limit(8).all())

    return render_template("admin/dashboard.html",
        total_customers=total_customers,
        total_tickets=total_tickets,
        open_tickets=open_tickets,
        in_progress=in_progress,
        resolved=resolved,
        closed=closed,
        total_plans=total_plans,
        total_users=total_users,
        my_tickets=my_tickets,
        cat_counts=cat_counts,
        plans=plans,
        recent_tickets=recent_tickets,
        period=period,
    )


# ── tickets ─────────────────────────────────────────────────────────────────

@admin_bp.route("/tickets")
@login_required
def tickets():
    status   = request.args.get("status",   "")
    category = request.args.get("category", "")
    q        = request.args.get("q",        "").strip()
    page     = request.args.get("page", 1, type=int)
    query    = Ticket.query
    if status:   query = query.filter_by(status=status)
    if category: query = query.filter_by(category=category)
    if q:
        like = f"%{q}%"
        query = query.filter(
            Ticket.name.ilike(like) | Ticket.email.ilike(like) |
            Ticket.ref.ilike(like)  | Ticket.subject.ilike(like)
        )
    pagination = query.order_by(Ticket.created_at.desc()).paginate(
        page=page, per_page=20, error_out=False
    )
    return render_template("admin/tickets.html",
                           pagination=pagination,
                           tickets=pagination.items,
                           statuses=TICKET_STATUSES, categories=TICKET_CATEGORIES,
                           status=status, category=category, q=q)


@admin_bp.route("/tickets/new-count")
@login_required
def tickets_new_count():
    count = Ticket.query.filter_by(status="open").count()
    return jsonify({"count": count})


@admin_bp.route("/tickets/bulk", methods=["POST"])
@login_required
def tickets_bulk():
    ids        = request.form.getlist("ticket_ids", type=int)
    new_status = request.form.get("bulk_status", "")
    if not ids or new_status not in TICKET_STATUSES:
        flash("Invalid bulk action.", "error")
        return redirect(url_for("admin.tickets"))
    updated = 0
    for tid in ids:
        t = db.session.get(Ticket, tid)
        if t:
            old = t.status
            t.status = new_status
            log_action("bulk_status_change", target_type="ticket", target_id=t.id,
                       detail=f"{old} → {new_status}")
            updated += 1
    db.session.commit()
    flash(f"{updated} ticket(s) updated to '{new_status}'.", "success")
    return redirect(url_for("admin.tickets"))


@admin_bp.route("/tickets/<int:tid>", methods=["GET", "POST"])
@login_required
def ticket_detail(tid):
    ticket    = db.get_or_404(Ticket, tid)
    all_users = User.query.filter_by(active=True).order_by(User.name).all()
    if request.method == "POST":
        action = request.form.get("action")
        if action == "reply":
            body = request.form.get("body", "").strip()
            if body:
                reply = TicketReply(
                    ticket_id=ticket.id,
                    author_id=current_user.id,
                    author_name=current_user.name,
                    body=body,
                )
                db.session.add(reply)
                ticket.status = "in progress"
                log_action("reply", target_type="ticket", target_id=ticket.id,
                           detail=f"Replied to {ticket.ref}")
                db.session.commit()
                # Send email notification to ticket submitter
                send_ticket_reply_notification(ticket, reply)
                # handle attachments
                upload_dir = os.path.join(current_app.instance_path, "uploads")
                os.makedirs(upload_dir, exist_ok=True)
                files = request.files.getlist("attachments")
                saved = 0
                for f in files:
                    if not f or not f.filename or saved >= MAX_FILES:
                        continue
                    ext = f.filename.rsplit(".", 1)[-1].lower() if "." in f.filename else ""
                    if ext not in ALLOWED_EXT:
                        continue
                    data = f.read()
                    if len(data) > MAX_FILE_SIZE:
                        continue
                    stored = f"{uuid.uuid4().hex}.{ext}"
                    with open(os.path.join(upload_dir, stored), "wb") as fh:
                        fh.write(data)
                    att = TicketAttachment(
                        ticket_id=ticket.id,
                        filename=stored,
                        original_name=f.filename,
                        mime_type=f.mimetype or "",
                    )
                    db.session.add(att)
                    saved += 1
                if saved:
                    db.session.commit()
                flash("Reply added.", "success")
        elif action == "status":
            new_status = request.form.get("status")
            if new_status in TICKET_STATUSES:
                old = ticket.status
                ticket.status = new_status
                log_action("status_change", target_type="ticket", target_id=ticket.id,
                           detail=f"{old} → {new_status}")
                db.session.commit()
                flash(f"Status updated to '{new_status}'.", "success")
        elif action == "assign":
            uid = request.form.get("assigned_to", type=int)
            ticket.assigned_to = uid if uid else None
            log_action("assign", target_type="ticket", target_id=ticket.id,
                       detail=f"Assigned to user_id={uid}")
            db.session.commit()
            flash("Ticket assigned.", "success")
        return redirect(url_for("admin.ticket_detail", tid=tid))
    replies     = ticket.replies.order_by(TicketReply.created_at).all()
    attachments = ticket.attachments.order_by(TicketAttachment.uploaded_at).all()
    return render_template("admin/ticket_detail.html", ticket=ticket,
                           replies=replies, statuses=TICKET_STATUSES,
                           all_users=all_users, attachments=attachments)


# ── ticket attachment download ───────────────────────────────────────────────

@admin_bp.route("/ticket/attachment/<int:aid>")
@login_required
def ticket_attachment_staff(aid):
    att = db.get_or_404(TicketAttachment, aid)
    upload_dir = os.path.join(current_app.instance_path, "uploads")
    path = os.path.join(upload_dir, att.filename)
    if not os.path.exists(path):
        abort(404)
    with open(path, "rb") as fh:
        data = fh.read()
    return Response(
        data,
        mimetype=att.mime_type or "application/octet-stream",
        headers={"Content-Disposition": f'attachment; filename="{att.original_name}"'},
    )


# ── customers ───────────────────────────────────────────────────────────────

@admin_bp.route("/customers")
@login_required
def customers():
    q     = request.args.get("q", "").strip()
    page  = request.args.get("page", 1, type=int)
    query = Customer.query
    if q:
        like  = f"%{q}%"
        query = query.filter(
            Customer.name.ilike(like) | Customer.email.ilike(like) |
            Customer.phone.ilike(like) | Customer.address.ilike(like)
        )
    pagination = query.order_by(Customer.created_at.desc()).paginate(
        page=page, per_page=20, error_out=False
    )
    return render_template("admin/customers.html",
                           pagination=pagination,
                           customers=pagination.items, q=q)


@admin_bp.route("/customers/export")
@admin_required
def customers_export():
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(["ID", "Name", "Email", "Phone", "Address", "Plan", "Joined"])
    for c in Customer.query.order_by(Customer.created_at.desc()).all():
        writer.writerow([
            c.id, c.name, c.email, c.phone, c.address,
            c.plan.name if c.plan else "",
            c.created_at.strftime("%Y-%m-%d"),
        ])
    return Response(
        buf.getvalue(),
        mimetype="text/csv",
        headers={"Content-Disposition": "attachment; filename=customers.csv"},
    )


@admin_bp.route("/customers/<int:cid>")
@login_required
def customer_detail(cid):
    customer = db.get_or_404(Customer, cid)
    tickets  = customer.tickets.order_by(Ticket.created_at.desc()).all()
    plans    = Plan.query.filter_by(active=True).all()
    return render_template("admin/customer_detail.html",
                           customer=customer, tickets=tickets, plans=plans)


@admin_bp.route("/customers/<int:cid>/edit", methods=["GET", "POST"])
@admin_required
def customer_edit(cid):
    customer = db.get_or_404(Customer, cid)
    plans    = Plan.query.filter_by(active=True).all()
    if request.method == "POST":
        customer.name    = request.form.get("name",    "").strip() or customer.name
        customer.email   = request.form.get("email",   "").strip().lower() or customer.email
        customer.phone   = request.form.get("phone",   "").strip()
        customer.address = request.form.get("address", "").strip()
        customer.notes   = request.form.get("notes",   "").strip()
        pid = request.form.get("plan_id", type=int)
        customer.plan_id = pid if pid else None
        log_action("edit_customer", target_type="customer", target_id=customer.id,
                   detail=f"Updated customer {customer.email}")
        db.session.commit()
        flash("Customer updated.", "success")
        return redirect(url_for("admin.customer_detail", cid=cid))
    return render_template("admin/customer_edit.html", customer=customer, plans=plans)


@admin_bp.route("/customers/add", methods=["GET", "POST"])
@admin_required
def customer_add():
    plans = Plan.query.filter_by(active=True).all()
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        if Customer.query.filter(db.func.lower(Customer.email) == email).first():
            flash("A customer with that email already exists.", "error")
            return render_template("admin/customer_add.html", plans=plans, form=request.form), 400
        c = Customer(
            name    = request.form.get("name",    "").strip(),
            email   = email,
            phone   = request.form.get("phone",   "").strip(),
            address = request.form.get("address", "").strip(),
            notes   = request.form.get("notes",   "").strip(),
            plan_id = request.form.get("plan_id", type=int) or None,
        )
        db.session.add(c)
        log_action("add_customer", target_type="customer", detail=f"Added customer {email}")
        db.session.commit()
        flash("Customer added.", "success")
        return redirect(url_for("admin.customers"))
    return render_template("admin/customer_add.html", plans=plans, form={})


# ── plans ────────────────────────────────────────────────────────────────────

@admin_bp.route("/plans")
@admin_required
def plans():
    plans = Plan.query.order_by(Plan.price).all()
    return render_template("admin/plans.html", plans=plans)


@admin_bp.route("/plans/add", methods=["GET", "POST"])
@admin_required
def plan_add():
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        if Plan.query.filter(db.func.lower(Plan.name) == name.lower()).first():
            flash("A plan with that name already exists.", "error")
            return render_template("admin/plan_form.html", plan=None, form=request.form), 400
        p = Plan(
            name        = name,
            speed       = request.form.get("speed", "").strip(),
            price       = float(request.form.get("price", 0) or 0),
            description = request.form.get("description", "").strip(),
        )
        db.session.add(p)
        log_action("add_plan", target_type="plan", detail=f"Added plan {name}")
        db.session.commit()
        flash("Plan added.", "success")
        return redirect(url_for("admin.plans"))
    return render_template("admin/plan_form.html", plan=None, form={})


@admin_bp.route("/plans/<int:pid>/edit", methods=["GET", "POST"])
@admin_required
def plan_edit(pid):
    plan = db.get_or_404(Plan, pid)
    if request.method == "POST":
        plan.name        = request.form.get("name",        "").strip() or plan.name
        plan.speed       = request.form.get("speed",       "").strip() or plan.speed
        plan.price       = float(request.form.get("price", plan.price) or plan.price)
        plan.description = request.form.get("description", "").strip()
        plan.active      = request.form.get("active") == "1"
        log_action("edit_plan", target_type="plan", target_id=plan.id,
                   detail=f"Updated plan {plan.name}")
        db.session.commit()
        flash("Plan updated.", "success")
        return redirect(url_for("admin.plans"))
    return render_template("admin/plan_form.html", plan=plan, form={})


# ── users (super_admin only) ─────────────────────────────────────────────────

@admin_bp.route("/users")
@super_required
def users():
    users = User.query.order_by(User.created_at.desc()).all()
    return render_template("admin/users.html", users=users)


@admin_bp.route("/users/add", methods=["GET", "POST"])
@super_required
def user_add():
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        if not EMAIL_RE.match(email):
            flash("Please enter a valid email address.", "error")
            return render_template("admin/user_form.html", user=None, form=request.form), 400
        if User.query.filter(db.func.lower(User.email) == email).first():
            flash("A user with that email already exists.", "error")
            return render_template("admin/user_form.html", user=None, form=request.form), 400
        pw = request.form.get("password", "")
        if len(pw) < 8:
            flash("Password must be at least 8 characters.", "error")
            return render_template("admin/user_form.html", user=None, form=request.form), 400
        u = User(
            name  = request.form.get("name",  "").strip(),
            email = email,
            role  = request.form.get("role",  "staff"),
        )
        u.set_password(pw)
        db.session.add(u)
        log_action("add_user", target_type="user", detail=f"Added user {email}")
        db.session.commit()
        flash("User created.", "success")
        return redirect(url_for("admin.users"))
    return render_template("admin/user_form.html", user=None, form={})


@admin_bp.route("/users/<int:uid>/edit", methods=["GET", "POST"])
@super_required
def user_edit(uid):
    user = db.get_or_404(User, uid)
    if request.method == "POST":
        user.name   = request.form.get("name",  "").strip() or user.name
        user.role   = request.form.get("role",  user.role)
        user.active = request.form.get("active") == "1"
        pw = request.form.get("password", "").strip()
        if pw:
            if len(pw) < 8:
                flash("Password must be at least 8 characters.", "error")
                return render_template("admin/user_form.html", user=user, form=request.form), 400
            user.set_password(pw)
        log_action("edit_user", target_type="user", target_id=user.id,
                   detail=f"Updated user {user.email}")
        db.session.commit()
        flash("User updated.", "success")
        return redirect(url_for("admin.users"))
    return render_template("admin/user_form.html", user=user, form={})


# ── audit log ────────────────────────────────────────────────────────────────

@admin_bp.route("/audit-log")
@admin_required
def audit_log():
    page = request.args.get("page", 1, type=int)
    pagination = (AuditLog.query
                  .order_by(AuditLog.created_at.desc())
                  .paginate(page=page, per_page=50, error_out=False))
    return render_template("admin/audit_log.html",
                           pagination=pagination,
                           logs=pagination.items)


# ── chat sessions (admin view) ───────────────────────────────────────────────

@admin_bp.route("/chats")
@login_required
def chats():
    page     = request.args.get("page", 1, type=int)
    pagination = (ChatSession.query
                  .order_by(ChatSession.last_seen.desc())
                  .paginate(page=page, per_page=20, error_out=False))
    return render_template("admin/chats.html",
                           pagination=pagination,
                           sessions=pagination.items)


@admin_bp.route("/chats/<int:sid>")
@login_required
def chat_detail(sid):
    chat_sess = db.get_or_404(ChatSession, sid)
    messages  = chat_sess.messages.order_by(ChatMessage.created_at).all()
    return render_template("admin/chat_detail.html",
                           chat_sess=chat_sess, messages=messages)
