"""真靶场：一个故意留洞的 HTTP 服务（纯标准库，零依赖）。

覆盖 8 个场景：
  /sqli?q=             SQL 注入（真 sqlite）
  /ssrf?url=           SSRF（真 fetch）
  /file?name=          路径穿越（真读文件）
  /search?q=           XSS（真反射）
  /user/<id>           IDOR（真越权）
  /login               JWT（真验签）
  /buy (POST)          竞态（真并发计数）
  /static/<name>       信息泄露（真 404 vs 200）

用法: python target_server.py [port]
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import re
import sqlite3
import sys
import threading
import urllib.parse
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

PORT = int(sys.argv[1]) if len(sys.argv) > 1 else 8765
SECRET = b"s3cr3t"
STOCK = {"n": 5}
LOCK = threading.Lock()

# ---------- 真数据 ----------
DB = sqlite3.connect(":memory:", check_same_thread=False)
DB.execute("CREATE TABLE users(id INTEGER, name TEXT, secret TEXT)")
DB.executemany("INSERT INTO users VALUES(?,?,?)", [
    (1, "alice", "alice-secret"),
    (2, "bob", "bob-secret"),
    (3, "carol", "carol-secret"),
])

ROOT = Path(__file__).resolve().parent / "_target_files"
ROOT.mkdir(exist_ok=True)
(ROOT / "public.txt").write_text("public data\n", encoding="utf-8")
SECRET_DIR = ROOT / "_secret"
SECRET_DIR.mkdir(exist_ok=True)
(SECRET_DIR / "flag.txt").write_text("THE-FLAG-IS-HERE\n", encoding="utf-8")

USERS = {1: {"role": "user", "data": "alice data"},
         2: {"role": "user", "data": "bob data"},
         3: {"role": "admin", "data": "admin data"}}

HITS = {"sqli": 0, "ssrf": 0, "file": 0, "xss": 0, "idor": 0,
        "jwt": 0, "race": 0, "infoleak": 0}


def b64(b: bytes) -> str:
    return base64.urlsafe_b64encode(b).rstrip(b"=").decode()


def unb64(s: str) -> bytes:
    return base64.urlsafe_b64decode(s + "=" * (-len(s) % 4))


def jwt_ok(tok: str) -> dict | None:
    """故意弱：alg=none 放行，空签名放行。"""
    try:
        h, p, sig = tok.split(".")
        hd = json.loads(unb64(h))
        pl = json.loads(unb64(p))
    except Exception:
        return None
    alg = str(hd.get("alg", "")).lower()
    if alg in ("none", "hs256"):
        if not sig:
            return pl
        want = hmac.new(SECRET, f"{h}.{p}".encode(), hashlib.sha256).digest()
        try:
            if hmac.compare_digest(want, unb64(sig)):
                return pl
        except Exception:
            return None
    return None


class H(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _send(self, code: int, body: str, ctype="text/plain; charset=utf-8"):
        b = body.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(b)))
        self.end_headers()
        self.wfile.write(b)

    def do_GET(self):
        u = urllib.parse.urlsplit(self.path)
        q = dict(urllib.parse.parse_qsl(u.query))
        path = u.path

        if path == "/stats":
            return self._send(200, json.dumps(HITS, indent=1))

        # W1 SQL 注入
        if path == "/sqli":
            val = q.get("q", "1")
            try:
                rows = DB.execute(
                    f"SELECT id, name FROM users WHERE id = {val}").fetchall()
            except sqlite3.Error as e:
                return self._send(500, f"sql error: {e}")
            if any(r[0] != 1 for r in rows):
                HITS["sqli"] += 1
            return self._send(200, json.dumps(rows))

        # W5 SSRF
        if path == "/ssrf":
            url = q.get("url", "")
            if not url:
                return self._send(400, "need url")
            try:
                with urllib.request.urlopen(url, timeout=3) as r:
                    body = r.read(2000).decode("utf-8", "replace")
            except Exception as e:
                return self._send(502, f"fetch failed: {e}")
            HITS["ssrf"] += 1
            return self._send(200, body)

        # W6 路径穿越 / W7 任意文件读
        if path == "/file":
            name = q.get("name", "public.txt")
            full = (ROOT / name).resolve()
            if not str(full).startswith(str(ROOT.resolve())):
                # 允许穿越：只要文件存在就读
                pass
            if not full.is_file():
                return self._send(404, f"not found: {name}")
            txt = full.read_text(encoding="utf-8", errors="replace")
            if "FLAG" in txt:
                HITS["file"] += 1
            return self._send(200, txt)

        # W9 XSS
        if path == "/search":
            val = q.get("q", "")
            if re.search(r"on[a-z]+\s*=|javascript:|<script", val, re.I):
                HITS["xss"] += 1
            return self._send(200, f"<html><body><h1>Results for {val}</h1></body></html>",
                              "text/html; charset=utf-8")

        # W14 IDOR / W3 命令注入（用 /ping）
        if path == "/ping":
            host = q.get("host", "127.0.0.1")
            import subprocess
            # 真命令位置：host 直接拼进 ping（经典命令注入点）
            # 真注入点：直接交给 cmd 执行（最经典、最容易注入的形态）
            # 最简注入点：输入直接交给 shell 执行
            try:
                r = subprocess.run(host, shell=True, capture_output=True,
                                   timeout=8)
                out = (r.stdout or b"").decode("utf-8", "replace") + \
                      (r.stderr or b"").decode("utf-8", "replace")
            except Exception as e:
                out = f"EXEC_ERR: {e}"
            if any(t in host for t in ("&", "|", ";", "`")):
                HITS["cmdi"] += 1
            return self._send(200, out)

        # W14 IDOR
        m = re.match(r"^/user/(\d+)$", path)
        if m:
            uid = int(m.group(1))
            # 故意不校验"你是不是这个用户"
            if uid in USERS:
                if uid != 1:
                    HITS["idor"] += 1
                return self._send(200, json.dumps(USERS[uid]))
            return self._send(404, "no user")

        # W18 信息泄露
        if path.startswith("/static/"):
            name = path[len("/static/"):]
            full = ROOT / name
            if full.is_file():
                if name.startswith((".git", ".env", "_secret")):
                    HITS["infoleak"] += 1
                return self._send(200, full.read_text(encoding="utf-8", errors="replace"))
            return self._send(404, "not found")

        # 健康
        if path in ("/", "/health"):
            return self._send(200, "ok")

        return self._send(404, "?")

    def do_POST(self):
        import subprocess
        u = urllib.parse.urlsplit(self.path)
        n = int(self.headers.get("Content-Length", 0))
        body = self.rfile.read(n).decode("utf-8", "replace")

        # W12 JWT
        if u.path == "/auth":
            tok = self.headers.get("Authorization", "").replace("Bearer ", "")
            pl = jwt_ok(tok)
            if pl and pl.get("role") == "admin":
                HITS["jwt"] += 1
                return self._send(200, json.dumps({"ok": True, "user": pl}))
            return self._send(401, '{"ok": false}')

        # W3 命令注入（POST 版：body 直接当命令）
        if u.path == "/ping2":
            import base64 as _b64
            if self.headers.get("Content-Type", "").startswith("application/x-b64"):
                try:
                    body = _b64.b64decode(body).decode("utf-8", "replace")
                except Exception as e:
                    return self._send(400, f"b64 err: {e}")
            try:
                import tempfile as _tf
                fo = _tf.NamedTemporaryFile(delete=False, suffix=".txt")
                fo.close()
                fe = _tf.NamedTemporaryFile(delete=False, suffix=".err")
                fe.close()
                with open(fo.name, "wb") as o, open(fe.name, "wb") as e2:
                    subprocess.run(["cmd", "/c", body.strip()],
                                   stdout=o, stderr=e2, stdin=subprocess.DEVNULL,
                                   timeout=8)
                out = Path(fo.name).read_bytes().decode("utf-8", "replace") + \
                      Path(fe.name).read_bytes().decode("utf-8", "replace")
                Path(fo.name).unlink(missing_ok=True)
                Path(fe.name).unlink(missing_ok=True)
            except Exception as e:
                out = f"EXEC_ERR: {e}"
            if any(x in body for x in ("&&", "||", ";", "|", "&")):
                HITS["cmdi"] += 1
            return self._send(200, out)

        # W17 竞态
        if u.path == "/buy":
            try:
                d = json.loads(body)
                qty = int(float(str(d.get("qty", 1)).strip()))
            except Exception:
                return self._send(400, "bad body")
            with LOCK:
                if STOCK["n"] >= qty:
                    STOCK["n"] -= qty
                    ok = True
                else:
                    ok = False
                    HITS["race"] += 1
            return self._send(200, json.dumps({"ok": ok, "left": STOCK["n"]}))

        return self._send(404, "?")


def main() -> None:
    srv = ThreadingHTTPServer(("127.0.0.1", PORT), H)
    print(f"target on http://127.0.0.1:{PORT}")
    print("  /stats  看各漏洞触发次数")
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        srv.shutdown()


if __name__ == "__main__":
    main()
