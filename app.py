import os
import secrets
import time
from datetime import timedelta

# Load .env BEFORE Config is imported so os.environ is populated when Config
# class attributes are evaluated.
try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

from flask import Flask, render_template, request, session, redirect, url_for, flash
from flask_login import LoginManager, current_user, logout_user
from flask_migrate import Migrate
from extensions import mail, limiter

from database.models import User, db
from database.seed import seed_if_empty
from database.migrate_plans import migrate_plans_if_needed
from routes.admin import admin_bp
from routes.auth import auth_bp
from routes.chat import chat_bp
from routes.public import public_bp
from utils import csrf_token, validate_csrf
from config import Config

# import chat models so db.create_all() picks them up
import chatbot.models  # noqa: F401


def create_app():
    app = Flask(__name__)

    os.makedirs(app.instance_path, exist_ok=True)

    # ── Secret key ────────────────────────────────────────────
    if Config.SECRET_KEY:
        app.config["SECRET_KEY"] = Config.SECRET_KEY
    else:
        key_path = os.path.join(app.instance_path, "secret_key")
        if os.path.exists(key_path):
            with open(key_path) as f:
                app.config["SECRET_KEY"] = f.read().strip()
        else:
            key = secrets.token_hex(32)
            with open(key_path, "w") as f:
                f.write(key)
            app.config["SECRET_KEY"] = key

    # ── Database ───────────────────────────────────────────────
    if Config.DATABASE_URL:
        db_uri = Config.DATABASE_URL
    else:
        db_path = os.path.join(app.instance_path, "bp_network.db")
        db_uri = "sqlite:///" + db_path

    app.config.update(
        SQLALCHEMY_DATABASE_URI=db_uri,
        SQLALCHEMY_TRACK_MODIFICATIONS=False,
        SQLALCHEMY_ENGINE_OPTIONS={
            "connect_args": {"check_same_thread": False},
            "pool_pre_ping": True,
        },
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
        PERMANENT_SESSION_LIFETIME=timedelta(hours=2),
        # Mail
        MAIL_SERVER=Config.MAIL_SERVER,
        MAIL_PORT=Config.MAIL_PORT,
        MAIL_USE_TLS=Config.MAIL_USE_TLS,
        MAIL_USERNAME=Config.MAIL_USERNAME,
        MAIL_PASSWORD=Config.MAIL_PASSWORD,
        MAIL_DEFAULT_SENDER=Config.MAIL_DEFAULT_SENDER,
        # Rate limiting
        RATELIMIT_STORAGE_URI=Config.RATELIMIT_STORAGE_URI,
    )

    db.init_app(app)
    Migrate(app, db)
    mail.init_app(app)
    limiter.init_app(app)

    lm = LoginManager()
    lm.login_view = "auth.login"
    lm.init_app(app)

    @lm.user_loader
    def load_user(uid):
        return db.session.get(User, int(uid))

    app.register_blueprint(public_bp)
    app.register_blueprint(auth_bp)
    app.register_blueprint(admin_bp)
    app.register_blueprint(chat_bp)

    app.jinja_env.globals["csrf_token"] = csrf_token

    @app.before_request
    def csrf_guard():
        if request.method == "POST" and not validate_csrf():
            if request.blueprint == "chat":
                return
            session.clear()
            return render_template("error.html", code=400,
                                   message="Your session expired. Go back and try again."), 400

        if current_user.is_authenticated:
            last = session.get("_last_active")
            if last and time.time() - last > 7200:
                logout_user()
                session.clear()
                flash("Your session has expired. Please log in again.", "error")
                return redirect(url_for("auth.login"))
            session["_last_active"] = time.time()

    @app.after_request
    def apply_headers(response):
        # Security headers
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "SAMEORIGIN"
        response.headers["X-XSS-Protection"] = "1; mode=block"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        response.headers["Permissions-Policy"] = "geolocation=(), microphone=(), camera=()"
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; "
            "style-src 'self' 'unsafe-inline'; "
            "script-src 'self' 'unsafe-inline'; "
            "img-src 'self' data:; "
            "font-src 'self';"
        )
        # Cache-Control
        ct = response.content_type or ""
        if request.path.startswith("/static/"):
            response.headers["Cache-Control"] = "public, max-age=31536000"
        elif "text/html" in ct:
            response.headers["Cache-Control"] = "no-cache"
        return response

    @app.context_processor
    def inject_user():
        return {"current_user": current_user}

    @app.errorhandler(403)
    def forbidden(_):
        return render_template("error.html", code=403,
                               message="You do not have permission to view that page."), 403

    @app.errorhandler(404)
    def not_found(_):
        return render_template("error.html", code=404,
                               message="The page you are looking for does not exist."), 404

    @app.errorhandler(429)
    def too_many_requests(_):
        return render_template("error.html", code=429,
                               message="Too many requests. Please wait a moment and try again."), 429

    with app.app_context():
        db.create_all()
        # WAL mode and performance PRAGMAs for SQLite
        if "sqlite" in db_uri:
            from sqlalchemy import text
            with db.engine.connect() as conn:
                conn.execute(text("PRAGMA journal_mode=WAL"))
                conn.execute(text("PRAGMA synchronous=NORMAL"))
                conn.execute(text("PRAGMA cache_size=10000"))
                conn.execute(text("PRAGMA foreign_keys=ON"))
                conn.commit()
        seed_if_empty()
        migrate_plans_if_needed()

    return app


app = create_app()

if __name__ == "__main__":
    app.run(debug=True, host="127.0.0.1", port=5000)
