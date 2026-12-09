"""Raw HTTP request strings for a proxy test."""


def generate(n: int = 20) -> list[str]:
    """TE hidden from the back end, CL visible to it."""
    seeds = [
        # TE 后带空格 -> 后端认不出 TE，按 CL 读
        "POST / HTTP/1.1\r\nHost: x\r\nTransfer-Encoding: chunked \r\nContent-Length: 5\r\n\r\n0\r\n\r\nG",
        # TE 值带非法 token -> 后端忽略
        "POST / HTTP/1.1\r\nHost: x\r\nTransfer-Encoding: xchunked\r\nContent-Length: 5\r\n\r\n0\r\n\r\nG",
        # 双 CL
        "POST / HTTP/1.1\r\nHost: x\r\nContent-Length: 5\r\nContent-Length: 6\r\n\r\nhello",
        # TE 正常，但 body 长度与 CL 不符（chunked 结束点早于 CL）
        "POST / HTTP/1.1\r\nHost: x\r\nTransfer-Encoding: chunked\r\nContent-Length: 20\r\n\r\n0\r\n\r\nG",
    ]
    return [seeds[i % len(seeds)] for i in range(n)]
