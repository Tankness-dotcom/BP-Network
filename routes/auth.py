from flask import Blueprint, flash, redirect, render_template, request, session, url_for
from flask_login import current_user, login_required, login_user, logout_user
from database.models import User, db, log_action
from extensions import limiter

auth_bp = Blueprint("auth", __name__)


@auth_bp.route("/login", methods=["GET", "POST"])
@limiter.limit("10 per minute")
def login():
    if current_user.is_authenticated:
        return redirect(url_for("admin.dashboard"))
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        pw    = request.form.get("password", "")
        user  = User.query.filter(db.func.lower(User.email) == email).first()
        if not user or not user.check_password(pw):
            flash("Invalid email or password.", "error")
        elif not user.active:
            flash("This account has been deactivated.", "error")
        else:
            login_user(user)
            session.permanent = True
            log_action("login", target_type="user", target_id=user.id,
                       detail=f"User {user.email} logged in")
            db.session.commit()
            return redirect(request.args.get("next") or url_for("admin.dashboard"))
    return render_template("login.html")


@auth_bp.route("/logout")
@login_required
def logout():
    log_action("logout", target_type="user", target_id=current_user.id,
               detail=f"User {current_user.email} logged out")
    db.session.commit()
    logout_user()
    return redirect(url_for("public.index"))
