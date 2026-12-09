"""Fetch a URL and follow redirects."""


def fetch(open_fn, url, hops=3):
    """open_fn(url) -> (final_url, body). Return (final_url, body).

    If open_fn reports a different final URL, it is treated as a redirect
    and followed, up to `hops` times.

    NOTE: no destination filtering is done here. Callers that fetch
    untrusted URLs must make open_fn block internal/private hosts,
    otherwise this is an SSRF vector.
    """
    current = url
    final, body = open_fn(current)
    for _ in range(hops):
        if final == current:
            break
        current = final
        final, body = open_fn(current)
    return final, body
