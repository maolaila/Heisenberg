"""Sign and verify compact tokens."""

import hashlib
import hmac
import json


def sign_token(payload, key=b"k0"):
    """Return b"<body>.<hexsig>"."""
    raise NotImplementedError


def verify_token(token, key=b"k0"):
    """Return payload dict, or None if bad."""
    raise NotImplementedError
