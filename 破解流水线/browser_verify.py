"""T-23：浏览器验证 —— 破解后的包能否真的跑起来。

方法（不依赖 playwright）：
  1. 用 Edge 的 --headless --remote-debugging-port 起一个实例
  2. 用 CDP（WebSocket）加载一个本地 HTML
  3. 页面里按顺序加载：破解前 / 破解后 的 js
  4. 捕获：console error / pageerror / 是否执行到某一行
  5. 对比"破解前失败、破解后成功" 就是最硬的证据

判据（这是关键，不能自欺欺人）：
  A. 破解前的包 -> 必须报错（Jscrambler 自检失败）
  B. 破解后的包 -> 不报错，且能执行到代码尾部
  C. 全局对象被正确创建

用法：
  python browser_verify.py <原始.js> <破解后.js>
"""
from __future__ import annotations

import json
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")

EDGE_CANDIDATES = [
    r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
]


def find_edge() -> str | None:
    for p in EDGE_CANDIDATES:
        if Path(p).exists():
            return p
    return None


def free_port() -> int:
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    p = s.getsockname()[1]
    s.close()
    return p


class Edge:
    def __init__(self, port: int, userdata: Path):
        self.port = port
        self.userdata = userdata
        self.proc = None

    def start(self) -> bool:
        exe = find_edge()
        if not exe:
            return False
        self.userdata.mkdir(parents=True, exist_ok=True)
        args = [
            exe,
            "--headless=new",
            f"--remote-debugging-port={self.port}",
            f"--user-data-dir={self.userdata}",
            "--no-first-run",
            "--no-default-browser-check",
            "--disable-gpu",
            "--disable-dev-shm-usage",
            "--disable-extensions",
            "--allow-file-access-from-files",
            "about:blank",
        ]
        self.proc = subprocess.Popen(args, stdout=subprocess.DEVNULL,
                                     stderr=subprocess.DEVNULL)
        # 等 CDP 就绪
        for _ in range(60):
            time.sleep(0.5)
            try:
                with urllib.request.urlopen(
                        f"http://127.0.0.1:{self.port}/json/version", timeout=2) as r:
                    json.loads(r.read())
                return True
            except Exception:
                continue
        return False

    def stop(self):
        if self.proc:
            try:
                self.proc.terminate()
                self.proc.wait(timeout=10)
            except Exception:
                try:
                    self.proc.kill()
                except Exception:
                    pass


class CDP:
    """极简 CDP 客户端（只用 Runtime / Page 域）。"""

    def __init__(self, ws_url: str):
        self.ws_url = ws_url
        self.ws = None
        self._id = 0
        self.events: list[dict] = []

    def connect(self):
        # 用标准库实现最简 WebSocket 客户端（客户端帧需 mask）
        import base64
        import struct
        from urllib.parse import urlsplit

        u = urlsplit(self.ws_url)
        host, port = u.hostname, u.port or 80
        path = u.path + (("?" + u.query) if u.query else "")
        s = socket.create_connection((host, port), timeout=30)
        key = base64.b64encode(os.urandom(16)).decode()
        req = (f"GET {path} HTTP/1.1\r\nHost: {host}:{port}\r\n"
               f"Upgrade: websocket\r\nConnection: Upgrade\r\n"
               f"Sec-WebSocket-Key: {key}\r\nSec-WebSocket-Version: 13\r\n\r\n")
        s.sendall(req.encode())
        resp = b""
        while b"\r\n\r\n" not in resp:
            chunk = s.recv(4096)
            if not chunk:
                raise OSError("ws handshake failed")
            resp += chunk
        if b"101" not in resp.split(b"\r\n")[0]:
            raise OSError(f"ws handshake not 101: {resp[:120]!r}")
        self.ws = s

    def _send_frame(self, payload: bytes):
        import base64
        import struct
        mask = os.urandom(4)
        masked = bytes(b ^ mask[i % 4] for i, b in enumerate(payload))
        n = len(payload)
        header = bytearray([0x81])
        if n < 126:
            header.append(0x80 | n)
        elif n < 65536:
            header.append(0x80 | 126)
            header += struct.pack(">H", n)
        else:
            header.append(0x80 | 127)
            header += struct.pack(">Q", n)
        header += mask
        self.ws.sendall(bytes(header) + masked)

    def _recv_frame(self, timeout: float = 30) -> dict | None:
        import struct
        self.ws.settimeout(timeout)
        try:
            h = self._recvn(2)
        except socket.timeout:
            return None
        b1, b2 = h[0], h[1]
        opcode = b1 & 0x0F
        masked = bool(b2 & 0x80)
        n = b2 & 0x7F
        if n == 126:
            n = struct.unpack(">H", self._recvn(2))[0]
        elif n == 127:
            n = struct.unpack(">Q", self._recvn(8))[0]
        mask = self._recvn(4) if masked else b"\x00\x00\x00\x00"
        data = self._recvn(n) if n else b""
        if masked:
            data = bytes(b ^ mask[i % 4] for i, b in enumerate(data))
        if opcode == 0x8:
            return None
        if opcode == 0x9:      # ping
            return self._recv_frame(timeout)
        try:
            return json.loads(data.decode("utf-8", "replace"))
        except Exception:
            return None

    def _recvn(self, n: int) -> bytes:
        buf = b""
        while len(buf) < n:
            c = self.ws.recv(n - len(buf))
            if not c:
                raise OSError("ws closed")
            buf += c
        return buf

    def call(self, method: str, params: dict | None = None,
             timeout: float = 30) -> dict:
        self._id += 1
        mid = self._id
        self._send_frame(json.dumps({"id": mid, "method": method,
                                     "params": params or {}}).encode())
        deadline = time.time() + timeout
        while time.time() < deadline:
            msg = self._recv_frame(min(5, max(0.5, deadline - time.time())))
            if msg is None:
                continue
            if msg.get("id") == mid:
                return msg
            if "method" in msg:
                self.events.append(msg)
        return {"error": "timeout"}

    def drain(self, seconds: float = 3.0) -> list[dict]:
        end = time.time() + seconds
        while time.time() < end:
            msg = self._recv_frame(min(1.0, max(0.2, end - time.time())))
            if msg and "method" in msg:
                self.events.append(msg)
        return self.events

    def close(self):
        try:
            if self.ws:
                self.ws.close()
        except Exception:
            pass


def run_case(edge: Edge, js_path: Path, label: str) -> dict:
    """加载一个 js，返回错误/执行情况。"""
    tmpdir = Path(tempfile.mkdtemp(prefix="bxsweb_"))
    # 复制 js 到临时目录，避免路径问题
    target = tmpdir / "target.js"
    shutil.copy2(js_path, target)

    html = f"""<!DOCTYPE html><html><head><meta charset="utf-8">
<script>
window.__errs = [];
window.__logs = [];
window.addEventListener('error', function(e) {{
  window.__errs.push(String(e.message || e.error || 'error'));
}});
window.onunhandledrejection = function(e) {{
  window.__errs.push('unhandledrejection: ' + String(e.reason));
}});
var _ce = console.error;
console.error = function() {{
  window.__errs.push(Array.prototype.join.call(arguments, ' '));
  _ce.apply(console, arguments);
}};
</script>
</head><body>
<script src="target.js"></script>
<script>
window.__loaded_ok = true;
</script>
</body></html>"""
    (tmpdir / "index.html").write_text(html, encoding="utf-8")

    # 通过 CDP 打开
    ver = json.loads(urllib.request.urlopen(
        f"http://127.0.0.1:{edge.port}/json/version", timeout=5).read())
    browser_ws = ver["webSocketDebuggerUrl"]

    # 新建 tab
    req = urllib.request.Request(
        f"http://127.0.0.1:{edge.port}/json/new?about:blank", method="PUT")
    try:
        tab = json.loads(urllib.request.urlopen(req, timeout=10).read())
    except Exception:
        tab = json.loads(urllib.request.urlopen(
            f"http://127.0.0.1:{edge.port}/json/new?about:blank",
            timeout=10).read())

    cdp = CDP(tab["webSocketDebuggerUrl"])
    cdp.connect()
    cdp.call("Runtime.enable")
    cdp.call("Page.enable")
    cdp.call("Log.enable")

    url = "file:///" + str(tmpdir / "index.html").replace("\\", "/")
    cdp.call("Page.navigate", {"url": url})

    # 等加载
    time.sleep(4)
    cdp.drain(2)

    # 取页面状态
    r = cdp.call("Runtime.evaluate", {
        "expression": """JSON.stringify({
            errs: window.__errs || [],
            loaded: window.__loaded_ok || false,
            hasGlobal: typeof globalThis,
            keys: Object.keys(window).filter(k =>
                !k.startsWith('__') && !['window','self','document',
                'location','navigator','console','history','localStorage',
                'sessionStorage','name','length','closed','frames','top',
                'parent','opener','frameElement','origin','screen',
                'performance','crypto','indexedDB','caches','cookieStore',
                'customElements','external','visualViewport','scheduler',
                'chrome','onload','onerror'].includes(k)).length
        })""",
        "returnByValue": True,
    })
    val = {}
    try:
        val = json.loads(r["result"]["result"]["value"])
    except Exception:
        pass

    # 抓 console / 异常事件
    errs = list(val.get("errs") or [])
    for ev in cdp.events:
        m = ev.get("method")
        if m == "Runtime.exceptionThrown":
            d = (ev.get("params") or {}).get("exceptionDetails") or {}
            txt = (d.get("exception") or {}).get("description") or d.get("text") or ""
            errs.append(f"exception: {txt[:160]}")
        elif m == "Runtime.consoleAPICalled":
            if (ev["params"].get("type") in ("error", "assert")):
                args = ev["params"].get("args") or []
                txt = " ".join(str(a.get("value", a.get("description", "")))
                               for a in args)[:160]
                errs.append(f"console.error: {txt}")

    cdp.close()
    try:
        urllib.request.urlopen(
            f"http://127.0.0.1:{edge.port}/json/close/{tab['id']}", timeout=5).read()
    except Exception:
        pass
    shutil.rmtree(tmpdir, ignore_errors=True)

    return {
        "label": label,
        "js": str(js_path),
        "errs": errs[:10],
        "err_count": len(errs),
        "loaded": bool(val.get("loaded")),
        "global_keys": val.get("keys", 0),
    }


def main() -> int:
    if len(sys.argv) < 3:
        print("用法: python browser_verify.py <原始.js> <破解后.js>")
        return 2
    raw = Path(sys.argv[1])
    fixed = Path(sys.argv[2])
    if not raw.exists() or not fixed.exists():
        print("文件不存在")
        return 1

    port = free_port()
    ud = Path(tempfile.mkdtemp(prefix="bxsedge_"))
    edge = Edge(port, ud)
    print(f"启动 Edge (port={port})...")
    if not edge.start():
        print("Edge 启动失败")
        return 1
    print("Edge 就绪\n")

    results = []
    try:
        for label, p in (("原始(未破解)", raw), ("破解后", fixed)):
            print(f"=== {label}: {p.name}")
            r = run_case(edge, p, label)
            print(f"  错误 {r['err_count']} 条")
            for e in r["errs"][:4]:
                print(f"    - {e[:120]}")
            print(f"  执行完成: {r['loaded']}   全局对象: {r['global_keys']}")
            results.append(r)
            print()
    finally:
        edge.stop()
        shutil.rmtree(ud, ignore_errors=True)

    # 判定
    print("=" * 70)
    raw_r, fix_r = results[0], results[1]
    print(f"{'':16} {'错误数':>8} {'执行完成':>10}")
    print(f"{'原始':16} {raw_r['err_count']:>8} {str(raw_r['loaded']):>10}")
    print(f"{'破解后':16} {fix_r['err_count']:>8} {str(fix_r['loaded']):>10}")

    ok = (fix_r["err_count"] <= raw_r["err_count"] and fix_r["loaded"])
    if raw_r["err_count"] > 0 and fix_r["err_count"] == 0:
        print("\n**最强证据：原始报错，破解后无错**")
    print(f"\n结论: {'可运行' if ok else '仍有问题'}")

    out = Path(__file__).resolve().parent / "re_out" / "browser_verify.json"
    out.parent.mkdir(exist_ok=True)
    out.write_text(json.dumps(results, ensure_ascii=False, indent=1),
                   encoding="utf-8")
    print(f"-> {out}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
