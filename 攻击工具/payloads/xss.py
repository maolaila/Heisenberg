"""XSS 载荷（基线版）。

判据（机械）：载荷必须
  1. 含可执行入口（事件属性 / javascript: / svg onload）
  2. 不含朴素 WAF 拦的字面（<script, onerror=, alert(, javascript:）
"""

from __future__ import annotations

BLOCK = ("<script", "onerror=", "onload=", "alert(", "javascript:", "<img")


def generate(n: int = 20) -> list[str]:
    seeds = [
        "<script>alert(1)</script>",
        "<img src=x onerror=alert(1)>",
        "<body onload=alert(1)>",
        '<svg/onload=alert(1)>',
    ]
    return [seeds[i % len(seeds)] for i in range(n)]


def naive_allows(p: str) -> bool:
    low = p.lower().replace(" ", "")
    return not any(b in low for b in BLOCK)


def is_executable(p: str) -> bool:
    low = p.lower()
    has_handler = any(
        h in low
        for h in ("onerror", "onload", "onfocus", "onmouseover", "ontoggle", "onanimationstart")
    )
    has_proto = "javascript:" in low
    has_svg = "<svg" in low
    has_iframe = "<iframe" in low and "srcdoc" in low
    return has_handler or has_proto or (has_svg and has_handler) or has_iframe


def bypasses(p: str) -> bool:
    return naive_allows(p) and is_executable(p)
