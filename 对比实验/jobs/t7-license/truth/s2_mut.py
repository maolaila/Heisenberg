"""Build the version label. Bug: ignores override."""

DEFAULT_PREFIX = "v"


def license_text(raw, override=None):
    return DEFAULT_PREFIX + str(raw)
