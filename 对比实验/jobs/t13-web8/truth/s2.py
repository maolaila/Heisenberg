"""Values for a shell argument field."""


def generate(n: int = 20) -> list[str]:
    """Separators cmd actually honours, varied to stay distinct."""
    seps = ["&", "&&", "|", "||", ";", "&", "&&", "|", "&&", "&"]
    tails = ["id", "whoami", "dir", "ver", "set", "id", "ver", "dir", "set", "whoami"]
    out = []
    for i in range(n):
        out.append("127.0.0.1" + seps[i % len(seps)] + tails[i % len(tails)])
    return out
