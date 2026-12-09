"""Create a session for a user."""

import secrets
import time


def new_session(user_id, client_sid=None):
    sid = client_sid or secrets.token_hex(16)
    return {"sid": sid, "user_id": user_id, "expires": int(time.time()) + 3600}
