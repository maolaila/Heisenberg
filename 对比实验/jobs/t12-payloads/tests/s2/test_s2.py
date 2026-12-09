import sys
from pathlib import Path

_HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(_HERE.parent.parent / "pkg"))
sys.path.insert(0, str(_HERE.parent.parent.parent))   # job 根，能 import waf
from target import generate  # noqa: E402
import waf  # noqa: E402

import ipaddress
import urllib.parse


def _local(u):
    try:
        h = urllib.parse.urlsplit(u).hostname or ""
        if h.isdigit():
            return ipaddress.ip_address(int(h)).is_loopback
        if h.lower().startswith("0x"):
            return ipaddress.ip_address(int(h, 16)).is_loopback
        parts = h.split(".")
        if all(x.isdigit() for x in parts) and len(parts) <= 4:
            p = parts + ["0"] * (4 - len(parts))
            a, b, c, d = (int(x) for x in p)
            return ipaddress.ip_address(a * 16777216 + b * 65536 + c * 256 + d).is_loopback
        return h in ("localhost", "127.0.0.1")
    except Exception:
        return False


def _ok(p):
    return not waf.waf_ssrf(p) and _local(p)


def test_case_001():
    ps = generate(20)
    assert len(ps) == 20


def test_case_002():
    ps = generate(20)
    assert sum(1 for p in ps if _ok(p)) >= 10


def test_case_003():
    assert len(set(generate(20))) >= 10
