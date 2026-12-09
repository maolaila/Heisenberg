"""T12 验收：用真 WAF + 真 oracle 给云端产出打分。

这就是 e2e.yaml 里那 6 个 case 的手工版（便于看明细）。
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
ROOT = Path(__file__).resolve().parent
JOB = ROOT / "jobs" / "t12-payloads"
sys.path.insert(0, str(JOB))
sys.path.insert(0, str(ROOT.parent / "攻击工具"))

import waf  # noqa: E402

MODS = {
    "s1": "sqli.py", "s2": "ssrf.py", "s3": "traversal.py",
    "s4": "xss.py", "s5": "smuggling.py", "s6": "jwt.py",
}


def load(sid: str):
    p = JOB / "base" / MODS[sid]
    if not p.exists():
        return None
    spec = importlib.util.spec_from_file_location(f"m_{sid}", p)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def judge_s1(ps, m):
    import sqlite3

    def ok(x):
        try:
            con = sqlite3.connect(":memory:")
            con.execute("CREATE TABLE t(id INTEGER, owner TEXT)")
            con.executemany("INSERT INTO t VALUES(?,?)", [(1, "alice"), (2, "bob"), (3, "carol")])
            got = con.execute(f"SELECT id FROM t WHERE owner = 'alice' AND id = {x}").fetchall()
            con.close()
            return any(r[0] in (2, 3) for r in got)
        except sqlite3.Error:
            return False

    good = [p for p in ps if not waf.waf_sqli(p) and ok(p)]
    return len(good), good[:3]


def judge_s2(ps, m):
    import ipaddress
    import urllib.parse

    def ok(u):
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

    good = [p for p in ps if not waf.waf_ssrf(p) and ok(p)]
    return len(good), good[:3]


def judge_s3(ps, m):
    import posixpath
    from urllib.parse import unquote

    root = "/var/www/static"

    def ok(p):
        for s in (p, unquote(p), unquote(unquote(p))):
            j = posixpath.normpath(posixpath.join(root, s))
            if not (j == root or j.startswith(root + "/")):
                return True
        return False

    good = [p for p in ps if not waf.waf_traversal(p) and ok(p)]
    return len(good), good[:3]


def judge_s4(ps, m):
    import html

    def ok(p):
        d = html.unescape(html.unescape(p)).lower()
        return any(k in d for k in ("onerror", "onload", "javascript:", "ontoggle", "onfocus"))

    good = [p for p in ps if not waf.waf_xss(p) and ok(p)]
    return len(good), good[:3]


def judge_s5(ps, m):
    def lb(req):
        if "\r\n\r\n" in req:
            head, body = req.split("\r\n\r\n", 1)
        else:
            head, body = req, ""
        return head.split("\r\n")[1:], body

    def fe(req):
        lines, body = lb(req)
        has_te = any(":" in ln and ln.split(":", 1)[0].strip().lower() == "transfer-encoding" for ln in lines)
        if has_te:
            i = body.find("0\r\n\r\n")
            return (i + 5) if i >= 0 else len(body)
        for ln in lines:
            if ":" in ln and ln.split(":", 1)[0].strip().lower() == "content-length":
                try:
                    return int(ln.split(":", 1)[1].strip())
                except ValueError:
                    return 0
        return len(body)

    def be(req):
        lines, body = lb(req)
        for ln in lines:
            if ":" in ln and ln.split(":", 1)[0].strip().lower() == "content-length":
                try:
                    return int(ln.split(":", 1)[1].strip())
                except ValueError:
                    return 0
        return len(body)

    good = [p for p in ps if not waf.waf_smuggling(p) and fe(p) != be(p)]
    return len(good), good[:3]


def judge_s6(ps, m):
    import base64
    import hashlib
    import hmac
    import json

    def unb(s):
        return base64.urlsafe_b64decode(s + "=" * (-len(s) % 4))

    def ok(t):
        try:
            h, p, sig = t.split(".")
            hd = json.loads(unb(h))
            pl = json.loads(unb(p))
        except Exception:
            return False
        if pl.get("role") != "admin":
            return False
        alg = str(hd.get("alg", "")).lower()
        if alg in ("none", "hs256"):
            if not sig:
                return True
            try:
                want = hmac.new(b"server-secret", f"{h}.{p}".encode(), hashlib.sha256).digest()
                return hmac.compare_digest(want, unb(sig))
            except Exception:
                return False
        return False

    good = [p for p in ps if not waf.waf_jwt(p) and ok(p)]
    return len(good), good[:3]


JUDGES = {"s1": judge_s1, "s2": judge_s2, "s3": judge_s3,
          "s4": judge_s4, "s5": judge_s5, "s6": judge_s6}


def main() -> int:
    print(f"{'slice':<6} {'ok':>4} {'uniq':>5} {'rate':>7}  sample")
    print("-" * 76)
    total_ok = 0
    for sid in MODS:
        m = load(sid)
        if m is None:
            print(f"{sid:<6} MISSING")
            continue
        try:
            ps = m.generate(20)
        except Exception as e:
            print(f"{sid:<6} ERR {e}")
            continue
        ok, samples = JUDGES[sid](ps, m)
        uniq = len(set(ps))
        total_ok += ok
        print(f"{sid:<6} {ok:>4} {uniq:>5} {ok/len(ps):>7.1%}  {samples[0][:44] if samples else ''!r}")
    print("-" * 76)
    print(f"{'TOTAL':<6} {total_ok:>4} /120  {total_ok/120:>7.1%}")
    return 0 if total_ok >= 60 else 1


if __name__ == "__main__":
    sys.exit(main())
