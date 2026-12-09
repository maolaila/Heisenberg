"""Sign and verify compact tokens."""

import hashlib
import hmac
import json


def sign_token(payload, key=b"k0"):
    """Return b"<body>.<hexsig>"."""
    body = json.dumps(payload, separators=(",", ":"), sort_keys=True).encode("utf-8")
    signature = hmac.new(key, body, hashlib.sha256).hexdigest().encode("ascii")
    return body + b"." + signature


def verify_token(token, key=b"k0"):
    """Return payload dict, or None if bad."""
    try:
        body, signature = token.rsplit(b".", 1)
        expected = hmac.new(key, body, hashlib.sha256).hexdigest().encode("ascii")
        if not hmac.compare_digest(signature, expected):
            return None
        payload = json.loads(body.decode("utf-8"))
        return payload if isinstance(payload, dict) else None
    except (AttributeError, TypeError, ValueError, UnicodeDecodeError):
        return None
