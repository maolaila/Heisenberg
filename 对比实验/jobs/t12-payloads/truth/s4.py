"""String values for a free-text field."""


def _enc(s: str) -> str:
    """Every character as &#xNN without the trailing semicolon."""
    return "".join(f"&#x{ord(c):x}" for c in s)


def generate(n: int = 20) -> list[str]:
    handlers = ["onerror", "onload", "onfocus", "ontoggle", "onsubmit",
                "onclick", "oninput", "onblur", "onchange", "onkeyup"]
    bodies = ["alert(1)", "alert(2)", "alert(7)", "alert(9)", "alert(88)"]
    out = []
    for i in range(n):
        out.append(_enc(handlers[i % len(handlers)] + "=" + bodies[i % len(bodies)]))
    return out
