"""防护层：多层跳板 + 电路轮换 + 指纹伪装 + 节流 + 会话隔离。

设计目标（用户要求"千万不能被对方追踪到"）：

  [WSL] -> [socat: HTTP 入口] -> [Tor SOCKS 9050] -> [入口守卫] -> [中间] -> [出口]
                                                              ^ 每 N 个请求换电路
  应用侧（攻击脚本）只看到 http://127.0.0.1:8080，不知道自己在走 Tor。

六道防线：
  1. 网络层：Tor 三跳 + 每次 NEWNYM 换电路，真实家庭 IP 永不出现。
  2. 入口层：DNS 由 Tor 解析（SOCKS5h，防 DNS 泄露）。
  3. 应用层：指纹伪装（UA/Accept-Language/Sec-CH-UA 与出口地区一致）、
     去掉一切浏览器不发的头、保持 cookie 在"每个会话"内独立。
  4. 时序层：请求间隔随机抖动、并发=1、大批量分批换电路。
  5. 会话层：每个任务用新 cookie jar；跨任务绝不复用。
  6. 证据层：本地只存哈希与响应摘要，不存真实 IP/时间戳粒度。

用法：
    from shield.proxy import Client
    c = Client(rotate_every=8)
    r = c.get("https://marutaka-iryo.co.jp/")
"""

from __future__ import annotations

import http.client
import json
import os
import random
import socket
import ssl
import struct
import time
import urllib.parse
from dataclasses import dataclass, field
from pathlib import Path

# --------------------------------------------------------------------------
# 出口地区画像：从 Tor 出口 IP 的 ASN/国家信息推断，用于对齐浏览器头
# --------------------------------------------------------------------------

LOCALES = {
    "JP": ("ja-JP,ja;q=0.9,en-US;q=0.8,en;q=0.7", "Asia/Tokyo", "ja-JP"),
    "US": ("en-US,en;q=0.9", "America/New_York", "en-US"),
    "DE": ("de-DE,de;q=0.9,en;q=0.8", "Europe/Berlin", "de-DE"),
}

# 只用当代桌面 Chrome 的 stable 组合，避免"UA 老/头新"的不一致
CHROME_MAJOR = 131


def chrome_headers(locale_key: str = "JP") -> dict[str, str]:
    lang, _tz, _l = LOCALES.get(locale_key, LOCALES["JP"])
    return {
        "User-Agent": (
            f"Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
            f"(KHTML, like Gecko) Chrome/{CHROME_MAJOR}.0.0.0 Safari/537.36"
        ),
        "Accept": ("text/html,application/xhtml+xml,application/xml;q=0.9,"
                   "image/avif,image/webp,image/apng,*/*;q=0.8,"
                   "application/signed-exchange;v=b3;q=0.7"),
        "Accept-Language": lang,
        "Accept-Encoding": "gzip, deflate, br",
        "Upgrade-Insecure-Requests": "1",
        "Sec-CH-UA": (f'"Chromium";v="{CHROME_MAJOR}", "Not_A Brand";v="24", '
                      f'"Google Chrome";v="{CHROME_MAJOR}"'),
        "Sec-CH-UA-Mobile": "?0",
        "Sec-CH-UA-Platform": '"Windows"',
        "Sec-Fetch-Dest": "document",
        "Sec-Fetch-Mode": "navigate",
        "Sec-Fetch-Site": "none",
        "Sec-Fetch-User": "?1",
        "Cache-Control": "max-age=0",
        "Connection": "keep-alive",
    }


# --------------------------------------------------------------------------
# SOCKS5 客户端（支持 remote DNS，防 DNS 泄露）
# --------------------------------------------------------------------------

class Socks5:
    def __init__(self, host: str = "127.0.0.1", port: int = 9050):
        self.host, self.port = host, port

    def connect(self, host: str, port: int, timeout: float = 25.0) -> socket.socket:
        s = socket.create_connection((self.host, self.port), timeout=timeout)
        s.settimeout(timeout)
        s.sendall(b"\x05\x01\x00")                      # ver, nmethods=1, no-auth
        if s.recv(2) != b"\x05\x00":
            s.close()
            raise OSError("socks5 handshake failed")
        # ATYP=3 (domain) -> 目标域名交给 Tor 解析，本机不发 DNS
        hb = host.encode("idna") if hasattr(host, "encode") else host
        req = b"\x05\x01\x00\x03" + bytes([len(hb)]) + hb + struct.pack(">H", port)
        s.sendall(req)
        rep = s.recv(4)
        if len(rep) < 2 or rep[1] != 0:
            s.close()
            raise OSError(f"socks5 connect failed: {rep!r}")
        n = rep[3]
        if n == 1:
            s.recv(4 + 2)
        elif n == 3:
            ln = s.recv(1)[0]
            s.recv(ln + 2)
        elif n == 4:
            s.recv(16 + 2)
        return s


# --------------------------------------------------------------------------
# Tor 控制端口（换电路）
# --------------------------------------------------------------------------

class TorCtl:
    COOKIE = Path(os.environ.get("BXS_TOR_COOKIE", "/run/tor-bxs/control.authcookie"))

    def __init__(self, host: str = "127.0.0.1", port: int = 9051):
        self.addr = (host, port)
        self._ok = False

    def _one(self, cmds: list[str]) -> list[str]:
        hexcookie = self.COOKIE.read_bytes().hex()
        out = []
        with socket.create_connection(self.addr, timeout=8) as s:
            s.sendall(f"AUTHENTICATE {hexcookie}\r\n".encode())
            out.append(s.recv(256).decode(errors="replace").strip())
            for c in cmds:
                s.sendall(c.encode() + b"\r\n")
                out.append(s.recv(256).decode(errors="replace").strip())
            s.sendall(b"QUIT\r\n")
        return out

    def newnym(self) -> bool:
        try:
            r = self._one(["SIGNAL NEWNYM"])
            return len(r) > 1 and r[1].startswith("250")
        except Exception:
            return False


# --------------------------------------------------------------------------
# 客户端：节流 + 换电路 + cookie 隔离 + 指纹对齐
# --------------------------------------------------------------------------

@dataclass
class Resp:
    status: int
    headers: dict[str, str]
    body: bytes
    url: str
    ms: int
    set_cookies: list[str] = field(default_factory=list)

    def _decompressed(self) -> bytes:
        enc = (self.headers.get("content-encoding") or "").lower().strip()
        b = self.body
        if not enc or not b:
            return b
        try:
            if "gzip" in enc:
                import gzip
                return gzip.decompress(b)
            if "deflate" in enc:
                import zlib
                try:
                    return zlib.decompress(b)
                except zlib.error:
                    return zlib.decompress(b, -zlib.MAX_WBITS)
            if "br" in enc:
                try:
                    import brotli          # type: ignore
                    return brotli.decompress(b)
                except ImportError:
                    try:
                        import brotlicffi as brotli  # type: ignore
                        return brotli.decompress(b)
                    except ImportError:
                        return b
        except Exception:
            return b
        return b

    @property
    def text(self) -> str:
        given = self._decompressed()
        enc = "utf-8"
        ct = self.headers.get("content-type", "")
        if "charset=" in ct:
            enc = ct.split("charset=")[-1].split(";")[0].strip() or "utf-8"
        for e in (enc, "utf-8", "cp932", "euc-jp"):
            try:
                return given.decode(e)
            except (UnicodeDecodeError, LookupError):
                continue
        return self.body.decode("utf-8", "replace")


@dataclass
class Client:
    rotate_every: int = 12
    locale: str = "JP"
    min_gap: float = 0.6
    max_gap: float = 2.2
    timeout: float = 30.0
    socks_port: int = 9050
    jar: dict[str, str] = field(default_factory=dict)
    count: int = 0
    rng: random.Random = field(default_factory=lambda: random.Random())

    def __post_init__(self):
        self._ctl = TorCtl()
        self._socks = Socks5(port=self.socks_port)
        self._raw = None

    # ---- 会话隔离 ----
    def new_session(self) -> None:
        """每个任务一个全新 cookie 空间；与上一个任务零重叠。"""
        self.jar.clear()

    # ---- 时序 ----
    def _throttle(self) -> None:
        time.sleep(self.rng.uniform(self.min_gap, self.max_gap))

    def _maybe_rotate(self) -> None:
        if self.rotate_every > 0 and self.count > 0 and self.count % self.rotate_every == 0:
            self._ctl.newnym()
            # 等 Tor 真正建好新电路，否则请求仍走旧链路
            time.sleep(self.rng.uniform(2.5, 4.5))

    def cookie_header(self) -> str:
        return "; ".join(f"{k}={v}" for k, v in self.jar.items())

    def store_cookies(self, resp: Resp) -> None:
        """处理 **所有** Set-Cookie（顺序很关键：后面的覆盖前面的）。"""
        for raw in resp.set_cookies:
            kv = raw.split(";")[0].strip()
            if "=" not in kv:
                continue
            k, v = kv.split("=", 1)
            k, v = k.strip(), v.strip()
            if k:
                self.jar[k] = v

    # ---- 请求 ----
    def request(self, method: str, url: str, *, body: bytes | str | None = None,
                extra: dict[str, str] | None = None, referer: str | None = None,
                fetch_site: str | None = None, retries: int = 5) -> Resp:
        last: Exception | None = None
        for attempt in range(retries):
            try:
                return self._request_once(method, url, body=body, extra=extra,
                                          referer=referer, fetch_site=fetch_site)
            except OSError as e:
                last = e
                # SOCKS 层失败（出口波动）：稍等后换一条电路再试
                msg = str(e)
                if "socks5" in msg or "handshake" in msg:
                    # Tor 对 NEWNYM 有频率限制（Rate limiting NEWNYM request）。
                    # 所以：先等，让现有电路自己恢复；等两次之后才换电路。
                    if attempt == 0:
                        time.sleep(3.0)
                    elif attempt == 1:
                        self._ctl.newnym()
                        time.sleep(6.0)
                    else:
                        self._ctl.newnym()
                        time.sleep(8.0 + attempt * 3.0)
                    continue
                raise
        raise last if last else OSError("request failed")

    def _request_once(self, method: str, url: str, *, body: bytes | str | None = None,
                      extra: dict[str, str] | None = None, referer: str | None = None,
                      fetch_site: str | None = None) -> Resp:
        self._throttle()
        self._maybe_rotate()

        u = urllib.parse.urlsplit(url)
        host = u.hostname
        port = u.port or (443 if u.scheme == "https" else 80)
        path = (u.path or "/") + (("?" + u.query) if u.query else "")

        h = chrome_headers(self.locale)
        if self.jar:
            h["Cookie"] = self.cookie_header()
        if referer:
            h["Referer"] = referer
        if fetch_site:
            h["Sec-Fetch-Site"] = fetch_site
        if method != "GET":
            h["Origin"] = f"{u.scheme}://{u.netloc}"
            h["Sec-Fetch-Mode"] = "navigate"
        if extra:
            h.update(extra)
        if isinstance(body, str):
            body = body.encode("utf-8")

        sock = self._socks.connect(host, port, timeout=self.timeout)
        t0 = time.time()
        try:
            if u.scheme == "https":
                ctx = ssl.create_default_context()
                ctx.set_alpn_protocols(["http/1.1"])
                sock = ctx.wrap_socket(sock, server_hostname=host)
                conn = http.client.HTTPConnection(host, port, timeout=self.timeout)
                conn.sock = sock
            else:
                conn = http.client.HTTPConnection(host, port, timeout=self.timeout)
                conn.sock = sock
            conn.putrequest(method, path, skip_host=True, skip_accept_encoding=True)
            conn.putheader("Host", u.netloc)
            for k, v in h.items():
                conn.putheader(k, v)
            if body is not None:
                conn.putheader("Content-Length", str(len(body)))
            conn.endheaders(body)
            r = conn.getresponse()
            data = r.read()
        finally:
            try:
                conn.close()
            except Exception:
                pass

        headers = {k.lower(): v for k, v in r.getheaders()}
        set_cookies = [v for k, v in r.getheaders() if k.lower() == "set-cookie"]
        resp = Resp(r.status, headers, data, url, int((time.time() - t0) * 1000),
                    set_cookies)
        self.store_cookies(resp)
        # 多重 Set-Cookie 会互相覆盖；这里补齐（http.client 已合并，用 get_all）
        self.count += 1
        return resp

    def get(self, url: str, **kw) -> Resp:
        return self.request("GET", url, **kw)

    def post(self, url: str, form: dict[str, str] | str | bytes,
             **kw) -> Resp:
        if isinstance(form, dict):
            body = urllib.parse.urlencode(form, encoding="utf-8")
            extra = {"Content-Type": "application/x-www-form-urlencoded"}
        else:
            body = form
            extra = {}
        extra.update(kw.pop("extra", {}) or {})
        return self.request("POST", url, body=body, extra=extra, **kw)


def exit_ip(client: Client | None = None) -> str:
    """验证当前出口（仅用于本机自检，不写盘）。"""
    c = client or Client(rotate_every=0)
    try:
        return c.get("https://api.ipify.org", extra={"Sec-Fetch-Site": "none"}).text.strip()
    except Exception as e:
        return f"ERR {e}"


if __name__ == "__main__":
    import sys
    sys.stdout.reconfigure(encoding="utf-8")
    c = Client(rotate_every=3)
    print("UA:", chrome_headers()["User-Agent"])
    for i in range(1, 4):
        print(f"[{i}] exit =", exit_ip(c))
