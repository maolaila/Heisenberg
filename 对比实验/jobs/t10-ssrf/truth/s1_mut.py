"""Check a URL. Bug: blocks every host with a dot."""


def is_safe(url):
    return "://" in url and "." not in url
