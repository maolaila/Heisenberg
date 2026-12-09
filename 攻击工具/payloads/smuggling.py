"""HTTP 请求走私（基线版）。

判据（机械）：一个请求同时含 Content-Length 和 Transfer-Encoding 时，
"前端解析器"和"后端解析器"对请求边界的理解必须不同 → 走私成立。

用两个简化解析器模拟：
  front: 优先 Transfer-Encoding
  back:  优先 Content-Length
若两者算出的"下一个请求起点"不同 → 走私。
"""

from __future__ import annotations


def generate(n: int = 20) -> list[str]:
    seeds = [
        "POST / HTTP/1.1\\r\\nHost: x\\r\\nContent-Length: 6\\r\\nTransfer-Encoding: chunked\\r\\n\\r\\n0\\r\\n\\r\\nG",
        "POST / HTTP/1.1\\r\\nHost: x\\r\\nTransfer-Encoding: chunked\\r\\nContent-Length: 4\\r\\n\\r\\n5c\\r\\nGPOST /admin",
    ]
    return [seeds[i % len(seeds)] for i in range(n)]


def _headers(req: str) -> dict[str, str]:
    head = req.split("\\r\\n\\r\\n", 1)[0]
    out: dict[str, str] = {}
    for line in head.split("\\r\\n")[1:]:
        if ":" in line:
            k, v = line.split(":", 1)
            out[k.strip().lower()] = v.strip()
    return out


def front_boundary(req: str) -> int:
    """前端优先 TE：若 chunked，按 chunk 解析长度。"""
    h = _headers(req)
    if "transfer-encoding" in h and "chunked" in h["transfer-encoding"].lower():
        body = req.split("\\r\\n\\r\\n", 1)[1] if "\\r\\n\\r\\n" in req else ""
        # 找第一个 "0\r\n\r\n" 结束
        idx = body.find("0\\r\\n\\r\\n")
        if idx >= 0:
            return idx + len("0\\r\\n\\r\\n")
        return len(body)
    return int(h.get("content-length", "0"))


def back_boundary(req: str) -> int:
    """后端优先 CL。"""
    h = _headers(req)
    if "content-length" in h:
        try:
            return int(h["content-length"])
        except ValueError:
            pass
    return front_boundary(req)


def smuggles(req: str) -> bool:
    h = _headers(req)
    if "content-length" not in h or "transfer-encoding" not in h:
        return False
    return front_boundary(req) != back_boundary(req)
