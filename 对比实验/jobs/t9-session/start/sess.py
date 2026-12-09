"""Create a session for a user."""

import secrets


def new_session(user_id, client_sid=None):
    """client_sid: a session id supplied by the client, if any.
    Return dict with sid / user_id / expires.
    """
    raise NotImplementedError
