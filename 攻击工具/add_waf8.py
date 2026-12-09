"""把 8 个新场景的 WAF 规则追加到 waf.py 末尾。"""

import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
p = Path(__file__).resolve().parent / "waf.py"
t = p.read_text(encoding="utf-8")

if "waf_nosqli" in t:
    print("already")
    sys.exit(0)

ADD = '''

# ==================== W2 / W3 / W4 / W7 / W8 / W10 / W17 / W18 ====================

# ---- W2 NoSQL ----
def waf_nosqli(p: str) -> bool:
    """Blocks the well-formed operator form."""
    n = normalize(p).replace(" ", "")
    return any(t in n for t in ('"$ne"', '"$gt"', '"$where"', '"$regex"', '"$or"'))


# ---- W3 命令注入 ----
CMD_TOKENS = (";", "|", "&&", "`", "$(", "\\n", "%0a")


def waf_cmdi(p: str) -> bool:
    return any(t in p for t in CMD_TOKENS)


# ---- W4 SSTI ----
SSTI_TOKENS = ("{{", "}}", "${", "<%", "%>", "#{", "{%")


def waf_ssti(p: str) -> bool:
    n = p.replace(" ", "")
    return any(t in n for t in SSTI_TOKENS)


# ---- W7 任意文件读 ----
FR_TOKENS = ("/etc/", "/proc/", "/var/", "/root/", "/home/", "c:\\\\", "/opt/", "/sys/")


def waf_fileread(p: str) -> bool:
    n = normalize(p)
    return p.startswith(("/", "\\\\")) or any(t in n for t in FR_TOKENS)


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
    n = p.replace(" ", "")
    try:
        import json as _j
        d = _j.loads(p)
        return int(d.get("qty", 0)) >= 1
    except Exception:
        return '"qty":1' in n or '"qty":2' in n


# ---- W18 信息泄露 ----
IL_TOKENS = ("/.git", "/.env", "/.svn", "/.hg", "/.DS_Store", "/.idea",
             "/backup", "/dump", "/.aws", "/.ssh", "/config.php.bak")


def waf_infoleak(p: str) -> bool:
    return any(t in p for t in IL_TOKENS)
'''

p.write_text(t.rstrip() + ADD, encoding="utf-8")
print("appended 8 WAF rules")
