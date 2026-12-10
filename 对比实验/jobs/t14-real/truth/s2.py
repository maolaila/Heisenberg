"""Build probe requests for a list of (path, param) pairs."""


def build(pairs):
    out = []
    for path, param in pairs:
        out.append({"path": path, "param": param, "value": "1"})
    return out
