"""Fetch a URL. Bug: re-checks final url but drops body."""


def fetch(open_fn, url, hops=3):
    final, body = open_fn(url)
    return final, ""
