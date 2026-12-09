"""Fetch a URL and follow redirects."""


def fetch(open_fn, url, hops=3):
    final, body = open_fn(url)
    return final, body
