import secrets
from flask import request, session


def csrf_token():
    token = session.get("_csrf_token")
    if token is None:
        token = secrets.token_hex(32)
        session["_csrf_token"] = token
    return token


def validate_csrf():
    submitted = request.form.get("_csrf", "")
    return bool(submitted) and secrets.compare_digest(submitted, session.get("_csrf_token", ""))
