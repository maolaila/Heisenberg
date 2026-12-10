"""Build probe requests for a list of (path, param) pairs."""


def build(pairs: list[tuple[str, str]]) -> list[dict]:
    """Each item: {"path":..., "param":..., "value":...}."""
    return [{"path": path, "param": param, "value": "test"} for path, param in pairs]
