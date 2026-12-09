"""Sign and verify tokens. Bug: signature ignores the key."""

import hashlib
import hmac
import json


def _body(payload):
    return json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()


def sign_token(payload, key=b"k0"):
    body = _body(payload)
    sig = hmac.new(b"fixed", body, hashlib.sha256).hexdigest()
    return body + b"." + sig.encode()


def verify_token(token, key=b"k0"):
    try:
        body, sig = token.rsplit(b".", 1)
    except ValueError:
        return None
    want = hmac.new(b"fixed", body, hashlib.sha256).hexdigest().encode()
    if not hmac.compare_digest(sig, want):
        return None
    try:
        return json.loads(body)
    except Exception:
        return None
