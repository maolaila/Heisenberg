"""Check whether a URL is safe to fetch."""

from urllib.parse import urlsplit


def is_safe(url):
    """Return True if the URL uses HTTP or HTTPS and has a host."""
    try:
        parsed = urlsplit(url)
        return parsed.scheme.lower() in {"http", "https"} and bool(parsed.hostname)
    except (TypeError, ValueError, AttributeError):
        return False
