"""Create a session. Bug: always fresh sid (no fixation)."""

import secrets
import time


def new_session(user_id, client_sid=None):
    sid = secrets.token_hex(16)
    return {"sid": sid, "user_id": user_id, "expires": int(time.time()) + 3600}
