"""Check whether a URL is safe to fetch."""

BLOCK = ("metadata", "internal")


def is_safe(url):
    low = url.lower()
    if not low.startswith(("http://", "https://")):
        return False
    return not any(b in low for b in BLOCK)
