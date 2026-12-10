"""Build the version label shown in the corner."""

DEFAULT_PREFIX = "v"


def license_text(raw, override=None):
    """raw: the value the engine supplies (may be None). override: caller-supplied label."""
    if override is not None:
        return override
    return DEFAULT_PREFIX + ("unknown" if raw is None else str(raw))
