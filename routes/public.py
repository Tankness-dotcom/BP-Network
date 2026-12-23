import os
import re
import uuid
from flask import (Blueprint, Response, abort, current_app, flash,
                   redirect, render_template, request, url_for)
from flask_login import current_user as cu
from database.models import Customer, Plan, Ticket, TicketAttachment, db
from database.seed import make_ref
from extensions import limiter
from utils_mail import send_ticket_confirmation

public_bp = Blueprint("public", __name__)
EMAIL_RE      = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
ALLOWED_EXT   = {"jpg", "jpeg", "png", "gif", "pdf"}
MAX_FILE_SIZE = 5 * 1024 * 1024   # 5 MB
MAX_FILES     = 3


@public_bp.route("/")
def index():
    plans = Plan.query.filter_by(active=True).order_by(Plan.price).all()
    return render_template("index.html", plans=plans)


@public_bp.route("/plans")
def plans():
    plans = Plan.query.filter_by(active=True).order_by(Plan.price).all()
    return render_template("plans.html", plans=plans)


@public_bp.route("/about")
def about():
    return render_template("about.html")


@public_bp.route("/support", methods=["GET", "POST"])
@limiter.limit("5 per minute", methods=["POST"])
def support():
    categories = ["inquiry", "question", "complaint", "repair", "message"]
    if request.method == "POST":
        d = {k: request.form.get(k, "").strip()
             for k in ("name", "email", "phone", "address", "category", "subject", "message")}
        errors = []
        if not d["name"]:                          errors.append("Please enter your name.")
        if not EMAIL_RE.match(d["email"]):         errors.append("Please enter a valid email address.")
        if not d["phone"]:                         errors.append("Please enter your phone number.")
        if d["category"] not in categories:        errors.append("Please select a request type.")
        if not d["subject"]:                       errors.append("Please enter a subject.")
        if not d["message"]:                       errors.append("Please describe your request.")
        if d["category"] == "repair" and not d["address"]:
            errors.append("A service address is required for repair requests.")

        if errors:
            for e in errors:
                flash(e, "error")
            return render_template("support.html", form=d, categories=categories), 400

        customer = Customer.query.filter(
            db.func.lower(Customer.email) == d["email"].lower()
        ).first()

        ticket = Ticket(
            ref=make_ref(),
            customer_id=customer.id if customer else None,
            name=d["name"], email=d["email"].lower(),
            phone=d["phone"], address=d["address"],
            category=d["category"], subject=d["subject"], message=d["message"],
        )
        db.session.add(ticket)
        db.session.commit()

        # handle file attachments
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

        # Send confirmation email (silently skips if mail not configured)
        send_ticket_confirmation(ticket)

        # Plain-text flash – no HTML tags to avoid XSS
        flash(
            f"Request submitted! Your reference number is {ticket.ref}. "
            f"Keep it to track your request.",
            "success"
        )
        return redirect(url_for("public.track", ref=ticket.ref, email=ticket.email))

    return render_template("support.html", form={}, categories=categories)


@public_bp.route("/track")
def track():
    ref   = request.args.get("ref",   "").strip().upper()
    email = request.args.get("email", "").strip().lower()
    ticket, searched = None, bool(ref and email)
    if searched:
        ticket = Ticket.query.filter(
            Ticket.ref == ref,
            db.func.lower(Ticket.email) == email,
        ).first()
        if ticket is None:
            flash("No ticket found with that reference number and email address.", "error")
    return render_template("track.html", ticket=ticket, ref=ref, email=email, searched=searched)


@public_bp.route("/ticket/attachment/<int:aid>")
def ticket_attachment(aid):
    att   = db.get_or_404(TicketAttachment, aid)
    ref   = request.args.get("ref",   "").strip().upper()
    email = request.args.get("email", "").strip().lower()
    if not (cu.is_authenticated or (
        ref == att.ticket.ref and email == att.ticket.email.lower()
    )):
        abort(403)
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


@public_bp.route("/robots.txt")
def robots_txt():
    content = (
        "User-agent: *\n"
        "Allow: /\n"
        "Disallow: /admin\n"
        "Disallow: /login\n"
        f"Sitemap: {request.url_root}sitemap.xml\n"
    )
    return Response(content, mimetype="text/plain")


@public_bp.route("/sitemap.xml")
def sitemap_xml():
    base  = request.url_root.rstrip("/")
    urls  = ["/", "/plans", "/about", "/support", "/track"]
    items = "".join(f"  <url><loc>{base}{u}</loc></url>\n" for u in urls)
    xml   = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        f"{items}"
        "</urlset>\n"
    )
    return Response(xml, mimetype="application/xml")
