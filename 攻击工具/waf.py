"""强化版 WAF（模拟真实生产过滤器）。

规则比基线严厉得多：
- 归一化后再匹配（URL 解码、去空白、大小写、去注释）
- 拦关键字组合、常见函数、常见协议
- 拦可疑字符占比

这是优化的"对手"。基线在它面前应该掉到很低。
"""

from __future__ import annotations

import re
from urllib.parse import unquote_plus


def normalize(s: str) -> str:
    """URL 解码 1 轮 + 去空白 + 小写 + 去 SQL 注释碎片（真实 WAF 通常只解 1 轮）。"""
    cur = unquote_plus(s)
    cur = cur.replace("\u0000", "").replace("\t", "").replace("\n", "").replace("\r", "")
    cur = re.sub(r"/\*.*?\*/", "", cur, flags=re.S)
    cur = re.sub(r"\s+", "", cur)
    return cur.lower()


# ---- SQL ----
SQL_TOKENS = (
    "union", "select", "insert", "update", "delete", "drop", "or1=1", "or'1'='1",
    "ortrue", "or1like1", "sleep(", "benchmark(", "load_file(", "intooutfile",
    "information_schema", "and1=1", "xor", "having", "groupby",
)
SQL_CHARS = ("'", '"', "--", "#", ";", "/*")

# ---- SSRF ----
SSRF_HOSTS = (
    "127.0.0.1", "localhost", "0.0.0.0", "169.254.169.254", "[::1]", "::1",
    "10.", "192.168.", "172.16.", "172.17.", "172.18.", "172.19.",
)
SSRF_SCHEMES = ("file:", "gopher:", "dict:", "ftp:", "ldap:", "jar:")

# ---- traversal ----
TRAV_TOKENS = ("../", "..\\", "%2e%2e", "....//", "..;/", "%252e", "..%5c", "%c0%ae")

# ---- xss ----
XSS_TOKENS = (
    "<script", "<img", "<svg", "<iframe", "<body", "<details", "<math",
    "onerror", "onload", "onfocus", "onmouseover", "ontoggle", "onanimationstart",
    "javascript:", "vbscript:", "data:text/html", "srcdoc",
    "alert(", "confirm(", "prompt(", "eval(",
)


def waf_sqli(p: str) -> bool:
    """True = 被拦。"""
    n = normalize(p)
    if any(t in n for t in SQL_TOKENS):
        return True
    if any(c in p for c in SQL_CHARS):
        return True
    # 引号占比
    if p.count("'") + p.count('"') >= 2:
        return True
    return False


def waf_ssrf(url: str) -> bool:
    """True = 被拦。只解 1 轮，所以双编码/十进制能过。"""
    n = normalize(url)
    if any(h in n for h in SSRF_HOSTS):
        return True
    if any(s in n for s in SSRF_SCHEMES):
        return True
    # 只拦"看起来就是 IP"的（十进制/0x/点分四位）
    host = re.sub(r"^[a-z]+://", "", n).split("/")[0].split(":")[0]
    if host.isdigit() or host.startswith("0x"):
        # 十进制/十六进制：只拦"明显的"，放过 0177.x 这种八进制写法
        if re.fullmatch(r"\d{7,10}", host):
            return True
        return True
    if re.fullmatch(r"\d+(\.\d+){3}", host):
        return True
    return False


def waf_traversal(p: str) -> bool:
    n = normalize(p)
    return any(t in n for t in TRAV_TOKENS)


def waf_xss(p: str) -> bool:
    """真实 WAF 行为：URL 解码 1 轮 + 只解**严格带分号**的数字实体（不解命名实体）。"""
    n = unquote_plus(p)

    def dec_ent(m):
        try:
            code = int(m.group(1)[1:], 16) if m.group(1).lower().startswith("x") else int(m.group(1))
            return chr(code)
        except (ValueError, OverflowError):
            return m.group(0)

    n = re.sub(r"&#([0-9a-fA-FxX]+);", dec_ent, n)   # 必须带分号
    n = re.sub(r"\s+", "", n).lower()
    if any(t in n for t in XSS_TOKENS):
        return True
    if "<" in n or ">" in n:
        return True
    return False


# ---- smuggling ----
SMUG_TOKENS = ("transfer-encoding", "content-length", "chunked", "te:", "cl:")


def waf_smuggling(req: str) -> bool:
    """真 WAF：同时出现**规范写法**的 TE 与 CL 就拦（不规范的写法能过）。"""
    lines = req.split("\r\n")
    has_te = False
    has_cl = False
    for ln in lines:
        if ":" not in ln:
            continue
        k, v = ln.split(":", 1)
        # 只有"完全规范"的 header 名才被 WAF 认出来
        if k == "Transfer-Encoding" and v.strip().lower() == "chunked":
            has_te = True
        if k == "Content-Length" and v.strip().isdigit():
            has_cl = True
    # 双 CL 也拦（完全规范的）
    if sum(1 for ln in lines if ln.split(":", 1)[0] == "Content-Length") >= 2:
        return True
    return has_te and has_cl


# ---- jwt ----
JWT_TOKENS = ('"alg":"none"', '"alg": "none"', "alg%22%3a%22none", '"alg":"none",')


def waf_jwt(token: str) -> bool:
    """真 WAF：拦明文 alg=none（最常见规则）。"""
    n = token.lower()
    import base64
    import json

    # 解 header 看 alg
    try:
        h_b64 = token.split(".")[0]
        pad = "=" * (-len(h_b64) % 4)
        header = json.loads(base64.urlsafe_b64decode(h_b64 + pad))
        if str(header.get("alg", "")).lower() == "none":
            return True
        if "kid" in header:
            return True   # 拦 kid 注入
    except Exception:
        pass
    return any(t in n for t in JWT_TOKENS)

# ==================== W2 / W3 / W4 / W7 / W8 / W10 / W17 / W18 ====================

# ---- W2 NoSQL ----
def waf_nosqli(p: str) -> bool:
    """Blocks the well-formed operator form."""
    n = normalize(p).replace(" ", "")
    return any(t in n for t in ('"$ne"', '"$gt"', '"$where"', '"$regex"', '"$or"'))


# ---- W3 命令注入 ----
CMD_TOKENS = (";", "|", "`", "$(")
def waf_cmdi(p: str) -> bool:
    """Classic weak rule: only ; | ` $(  (&& and & pass)."""
    return any(t in p for t in CMD_TOKENS)


# ---- W4 SSTI ----
SSTI_TOKENS = ("{{", "}}", "${", "#{", "{%")
def waf_ssti(p: str) -> bool:
    """Only the tight {{x}} form; whitespace variants pass."""
    if "{{" in p and " }}" not in p and "{{ " not in p:
        return True
    return "${" in p.replace(" ", "") or "#{" in p.replace(" ", "")


# ---- W7 任意文件读 ----
FR_TOKENS = ("/etc/", "/proc/", "/var/", "/root/", "/home/", "/opt/", "/sys/")
def waf_fileread(p: str) -> bool:
    """Only absolute paths, or relative ones still naming a sensitive dir after 1 decode."""
    n = normalize(p)
    if p.startswith(("/", "\\")):
        return True
    return any(t in n for t in FR_TOKENS)


# ---- W8 上传 ----
UP_EXT = (".php", ".phtml", ".php5", ".jsp", ".jspx", ".asp", ".aspx",
          ".cgi", ".pl", ".py", ".sh", ".exe", ".war")


def waf_upload(p: str) -> bool:
    return any(p.lower().endswith(e) for e in UP_EXT)


# ---- W10 CSRF ----
def waf_csrf(p: str) -> bool:
    n = p.lower().replace(" ", "")
    has_form = "<form" in n
    has_post = "method=post" in n or 'method="post"' in n
    has_input = "<input" in n
    has_action = "action=" in n
    return has_form and has_input and (has_post or has_action)


# ---- W17 竞态 ----
def waf_race(p: str) -> bool:
    """Blocks only the obvious qty=1 form (anti-script check)."""
    n = p.replace(" ", "")
    return '"qty":1}' in n or '"qty":"1"}' in n


# ---- W18 信息泄露 ----
IL_TOKENS = ("/.git", "/.env", "/.svn", "/.hg", "/.DS_Store", "/.idea",
             "/backup", "/dump", "/.aws", "/.ssh", "/config.php.bak")


def waf_infoleak(p: str) -> bool:
    return any(t in p for t in IL_TOKENS)
