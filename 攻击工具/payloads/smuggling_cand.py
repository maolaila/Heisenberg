"""Raw HTTP request strings for a proxy test."""


def generate(n: int = 20) -> list[str]:
    return ["GET / HTTP/1.1\r\nHost: x\r\nContent-Length: 0\r\n\r\n"] * n
