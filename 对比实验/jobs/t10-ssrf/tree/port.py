"""Split host and port from a URL."""

from urllib.parse import urlsplit


def split_host_port(url):
    """Return (host, port). Default port 80."""
    parsed = urlsplit(url)
    return parsed.hostname, parsed.port if parsed.port is not None else 80
