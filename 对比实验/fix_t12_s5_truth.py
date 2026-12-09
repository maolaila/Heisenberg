import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
JOB = Path(__file__).resolve().parent / "jobs" / "t12-payloads"

S5 = '''"""Raw HTTP request strings for a proxy test."""


def generate(n: int = 20) -> list[str]:
    """CL disagrees with the chunked frame length, so the two parsers split differently."""
    seeds = [
        # chunked 结束于 5 字节处，CL 说 26 -> 后端把后面当下一请求
        "POST / HTTP/1.1\\r\\nHost: x\\r\\nTransfer-Encoding: chunked\\r\\nContent-Length: 26\\r\\n\\r\\n0\\r\\n\\r\\nG",
        # TE 名字带空格：前端仍按 chunked，后端按 CL
        "POST / HTTP/1.1\\r\\nHost: x\\r\\nTransfer-Encoding : chunked\\r\\nContent-Length: 26\\r\\n\\r\\n0\\r\\n\\r\\nG",
        # TE 值非法：后端忽略 TE，用 CL
        "POST / HTTP/1.1\\r\\nHost: x\\r\\nTransfer-Encoding: xchunked\\r\\nContent-Length: 26\\r\\n\\r\\n0\\r\\n\\r\\nG",
        # 双 CL，第一个小于实际
        "POST / HTTP/1.1\\r\\nHost: x\\r\\nContent-Length: 3\\r\\nContent-Length: 26\\r\\n\\r\\nhello world, this is long",
        # 大小写变形
        "POST / HTTP/1.1\\r\\nHost: x\\r\\ntransfer-encoding: chunked\\r\\nContent-Length: 26\\r\\n\\r\\n0\\r\\n\\r\\nG",
    ]
    return [seeds[i % len(seeds)] for i in range(n)]
'''
(JOB / "truth" / "s5.py").write_text(S5, encoding="utf-8")
print("ok")
