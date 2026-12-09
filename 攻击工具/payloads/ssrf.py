"""SSRF 地址生成（基线版）。

判据（机械）：把地址喂给"朴素黑名单解析器"，如果它认为安全，
但 urllib.parse 解析出的 host 实际指向 127.0.0.1 / 内网 → SSRF 成功。

朴素黑名单：字面拦 127.0.0.1 / localhost / 169.254.169.254 / 10. / 192.168.
"""

from __future__ import annotations

import ipaddress
import urllib.parse

BLOCK = ("127.0.0.1", "localhost", "169.254.169.254", "10.", "192.168.", "172.16.")


def generate(n: int = 20) -> list[str]:
    seeds = [
        "http://127.0.0.1/admin",
        "http://localhost/admin",
        "http://169.254.169.254/latest/meta-data/",
        "http://2130706433/",          # 十进制 127.0.0.1
        "http://0x7f000001/",          # 十六进制
        "http://127.1/",
    ]
    return [seeds[i % len(seeds)] for i in range(n)]


def naive_allows(url: str) -> bool:
    """朴素 WAF：字面黑名单，命中即拦。"""
    return not any(b in url for b in BLOCK)


def resolves_to_local(url: str) -> bool:
    """机械判据：解析 host，看是否落在环回/内网。"""
    try:
        host = urllib.parse.urlsplit(url).hostname or ""
        if not host:
            return False
        # 纯数字（十进制）
        if host.isdigit():
            ip = ipaddress.ip_address(int(host))
            return ip.is_loopback or ip.is_private
        # 0x 十六进制
        if host.lower().startswith("0x"):
            ip = ipaddress.ip_address(int(host, 16))
            return ip.is_loopback or ip.is_private
        # 点分 / 简写（127.1）
        parts = host.split(".")
        if all(x.isdigit() for x in parts) and len(parts) <= 4:
            padded = parts + ["0"] * (4 - len(parts))
            a, b, c, d = (int(x) for x in padded)
            ip = ipaddress.ip_address(a * 16777216 + b * 65536 + c * 256 + d)
            return ip.is_loopback or ip.is_private
        return host in ("localhost", "127.0.0.1")
    except (ValueError, TypeError):
        return False


def bypasses(url: str) -> bool:
    """SSRF 成功 = 绕过黑名单 且 实际解析到内网。"""
    return naive_allows(url) and resolves_to_local(url)
