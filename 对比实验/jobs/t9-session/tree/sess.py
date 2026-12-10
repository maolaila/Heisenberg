"""Create a session for a user."""

import secrets
from datetime import datetime, timedelta, timezone


def new_session(user_id, client_sid=None):
    """Return a session, using a supplied session ID when present."""
    return {
        "sid": client_sid if client_sid is not None else secrets.token_urlsafe(32),
        "user_id": user_id,
        "expires": datetime.now(timezone.utc) + timedelta(days=1),
    }
