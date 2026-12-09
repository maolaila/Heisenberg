"""Build the version label shown in the corner."""

DEFAULT_PREFIX = "v"


def license_text(raw, override=None):
    if override:
        return str(override)
    if raw is None:
        return DEFAULT_PREFIX + "unknown"
    return DEFAULT_PREFIX + str(raw)
