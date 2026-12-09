"""Read or extend a session."""


def touch(session, now, extend_s=0):
    if extend_s:
        session["expires"] = session.get("expires", now) + extend_s
    return session
