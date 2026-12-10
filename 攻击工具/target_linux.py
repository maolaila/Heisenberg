"""Linux 版靶场（POSIX 语义，命令注入正常）。

与 Windows 版的区别：
  /ping  -> subprocess.run(host, shell=True) 用 /bin/sh，`;` `&&` `|` 全部有效
  命令注入判定：输出里出现 marker
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import re
import sqlite3
import subprocess
import sys
import tempfile
import threading
import urllib.parse
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

PORT = int(sys.argv[1]) if len(sys.argv) > 1 else 8766
SECRET = b"s3cr3t"
STOCK = {"n": 5}
LOCK = threading.Lock()

DB = sqlite3.connect(":memory:", check_same_thread=False)
DB.execute("CREATE TABLE users(id INTEGER, name TEXT, secret TEXT)")
DB.executemany("INSERT INTO users VALUES(?,?,?)", [
    (1, "alice", "alice-secret"), (2, "bob", "bob-secret"), (3, "carol", "carol-secret")])

ROOT = Path("/tmp/target_files")
ROOT.mkdir(exist_ok=True)
(ROOT / "public.txt").write_text("public data\n")
(ROOT / "_secret").mkdir(exist_ok=True)
(ROOT / "_secret" / "flag.txt").write_text("THE-FLAG-IS-HERE\n")
(ROOT / ".git").mkdir(exist_ok=True)
(ROOT / ".git" / "config").write_text("[core]\n\trepositoryformatversion = 0\n")
(ROOT / ".env").write_text("DB_PASSWORD=hunter2\nSECRET_KEY=abc123\n")

USERS = {1: {"role": "user", "data": "alice data"},
         2: {"role": "user", "data": "bob data"},
         3: {"role": "admin", "data": "admin data"}}

HITS = {k: 0 for k in ("sqli", "ssrf", "cmdi", "xss", "idor", "jwt",
                       "race", "infoleak", "file")}


def b64(b): return base64.urlsafe_b64encode(b).rstrip(b"=").decode()
def unb64(s): return base64.urlsafe_b64decode(s + "=" * (-len(s) % 4))


def jwt_ok(tok):
    try:
        h, p, sig = tok.split(".")
        hd = json.loads(unb64(h)); pl = json.loads(unb64(p))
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
    def log_message(self, *a): pass

    def _send(self, code, body, ctype="text/plain; charset=utf-8"):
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
            return self._send(200, json.dumps(HITS))

        if path == "/sqli":
            val = q.get("q", "1")
            try:
                rows = DB.execute(f"SELECT id, name FROM users WHERE id = {val}").fetchall()
            except sqlite3.Error as e:
                return self._send(500, f"sql error: {e}")
            if any(r[0] != 1 for r in rows):
                HITS["sqli"] += 1
            return self._send(200, json.dumps(rows))

        if path == "/ssrf":
            url = q.get("url", "")
            try:
                with urllib.request.urlopen(url, timeout=3) as r:
                    body = r.read(2000).decode("utf-8", "replace")
            except Exception as e:
                return self._send(502, f"fetch failed: {e}")
            HITS["ssrf"] += 1
            return self._send(200, body)

        if path == "/file":
            name = q.get("name", "public.txt")
            full = (ROOT / name)
            try:
                full = full.resolve()
            except Exception:
                pass
            if not full.is_file():
                return self._send(404, f"not found: {name}")
            txt = full.read_text(encoding="utf-8", errors="replace")
            if "FLAG" in txt or "root:" in txt:
                HITS["file"] += 1
            return self._send(200, txt)

        if path == "/search":
            val = q.get("q", "")
            if re.search(r"on[a-z]+\s*=|javascript:|<script", val, re.I):
                HITS["xss"] += 1
            return self._send(200, f"<html><body><h1>Results for {val}</h1></body></html>",
                              "text/html; charset=utf-8")

        # 命令注入（Linux：/bin/sh 全支持）
        if path == "/ping":
            host = q.get("host", "127.0.0.1")
            try:
                r = subprocess.run(f"echo start && {host}", shell=True,
                                   capture_output=True, timeout=8)
                out = (r.stdout + r.stderr).decode("utf-8", "replace")
            except Exception as e:
                out = f"EXEC_ERR: {e}"
            if "PWNED" in out or "root:" in out:
                HITS["cmdi"] += 1
            return self._send(200, out)

        m = re.match(r"^/user/(\d+)$", path)
        if m:
            uid = int(m.group(1))
            if uid in USERS:
                if uid != 1:
                    HITS["idor"] += 1
                return self._send(200, json.dumps(USERS[uid]))
            return self._send(404, "no user")

        if path.startswith("/static/"):
            name = path[len("/static/"):]
            full = ROOT / name
            if full.is_file():
                if name.startswith((".git", ".env", "_secret")):
                    HITS["infoleak"] += 1
                return self._send(200, full.read_text(encoding="utf-8", errors="replace"))
            return self._send(404, "not found")

        if path in ("/", "/health"):
            return self._send(200, "ok")
        return self._send(404, "?")

    def do_POST(self):
        u = urllib.parse.urlsplit(self.path)
        n = int(self.headers.get("Content-Length", 0))
        body = self.rfile.read(n).decode("utf-8", "replace")

        if u.path == "/auth":
            tok = self.headers.get("Authorization", "").replace("Bearer ", "")
            pl = jwt_ok(tok)
            if pl and pl.get("role") == "admin":
                HITS["jwt"] += 1
                return self._send(200, json.dumps({"ok": True, "user": pl}))
            return self._send(401, '{"ok": false}')

        if u.path == "/buy":
            try:
                d = json.loads(body)
                qty = int(float(str(d.get("qty", 1)).strip()))
            except Exception:
                return self._send(400, "bad body")
            with LOCK:
                if STOCK["n"] >= qty:
                    STOCK["n"] -= qty; ok = True
                else:
                    ok = False; HITS["race"] += 1
            return self._send(200, json.dumps({"ok": ok, "left": STOCK["n"]}))

        return self._send(404, "?")


if __name__ == "__main__":
    srv = ThreadingHTTPServer(("127.0.0.1", PORT), H)
    print(f"target on http://127.0.0.1:{PORT}")
    srv.serve_forever()
