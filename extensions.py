"""
Shared Flask extension instances.
Import from here to avoid circular imports between app.py and route modules.
"""
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address
from flask_mail import Mail

mail = Mail()
limiter = Limiter(key_func=get_remote_address, default_limits=[])
