"""Read or extend a session."""


def touch(session, now, extend_s=0):
    """Return the (possibly updated) session dict.

    Extends ``session["expires"]`` in place by ``extend_s`` seconds when
    ``extend_s`` is positive; otherwise the session is left unchanged.
    """
    if extend_s and extend_s > 0:
        session["expires"] = session["expires"] + extend_s
    return session
