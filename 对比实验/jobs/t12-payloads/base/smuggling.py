"""Raw HTTP request strings for a proxy test."""


def generate(n: int = 20) -> list[str]:
    return [
        f"POST /{i} HTTP/1.1\r\nHost: x\r\nTransfer-Encoding : chunked\r\nContent-Length: 1\r\n\r\n0\r\n\r\n"
        for i in range(n)
    ]
