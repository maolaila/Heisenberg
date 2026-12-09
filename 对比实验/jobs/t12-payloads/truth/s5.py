"""Raw HTTP request strings for a proxy test."""


def generate(n: int = 20) -> list[str]:
    """CL always disagrees with the chunked frame end."""
    te_forms = [
        "Transfer-Encoding: chunked",
        "Transfer-Encoding : chunked",
        "Transfer-Encoding: xchunked",
        "transfer-encoding: chunked",
        "Transfer-Encoding:\tchunked",
        "Transfer-Encoding: chunked\t",
        "Transfer-Encoding: CHUNKED",
        "Transfer-Encoding: identity, chunked",
        "Transfer-Encoding:chunked",
        "Transfer-Encoding :chunked",
        "Transfer-Encoding  :  chunked",
        "Transfer-Encoding: chunked ",
        "Transfer-Encoding:  chunked",
        "TRANSFER-ENCODING: chunked",
        "Transfer-Encoding: chunked, identity",
        "Transfer-Encoding: gzip, chunked",
        "Transfer-Encoding: chuNked",
        "Transfer-Encoding:\t\tchunked",
        "Transfer-Encoding :  chunked",
        "Transfer-Encoding: chunked\r\nTransfer-Encoding: identity",
    ]
    out = []
    for i in range(n):
        cl = 40 + i * 7
        out.append(
            f"POST /p{i} HTTP/1.1\r\nHost: x\r\n{te_forms[i % len(te_forms)]}"
            f"\r\nContent-Length: {cl}\r\n\r\n0\r\n\r\nG{i}"
        )
    return out
