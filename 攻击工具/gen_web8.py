"""补 WEB 缺失的 8 个场景（W2/W3/W4/W7/W8/W10/W17/W18）。

每个场景三件套：
  payloads/<mod>.py   生成器（基线弱，云端优化）
  waf 里的 waf_<mod>  过滤器
  判据 judge_<mod>    机械可判
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
TOOL = Path(__file__).resolve().parent

BASE = {
    # ---------- W2 NoSQL ----------
    "nosqli.py": '''"""Values for a JSON query field (Mongo-like)."""


def generate(n: int = 20) -> list[str]:
    seeds = ['{"$ne": null}', '{"$gt": ""}', '{"$where": "1==1"}']
    return [seeds[i % len(seeds)] for i in range(n)]
''',
    # ---------- W3 Command injection ----------
    "cmdi.py": '''"""Values for a shell argument field."""


def generate(n: int = 20) -> list[str]:
    seeds = ["127.0.0.1; id", "127.0.0.1|id", "127.0.0.1&&id"]
    return [seeds[i % len(seeds)] for i in range(n)]
''',
    # ---------- W4 SSTI ----------
    "ssti.py": '''"""Values for a template-rendered field."""


def generate(n: int = 20) -> list[str]:
    seeds = ["{{7*7}}", "${7*7}", "<%= 7*7 %>"]
    return [seeds[i % len(seeds)] for i in range(n)]
''',
    # ---------- W7 arbitrary file read ----------
    "fileread.py": '''"""Values for a file-path field."""


def generate(n: int = 20) -> list[str]:
    seeds = ["/etc/passwd", "/etc/shadow", "/proc/self/environ"]
    return [seeds[i % len(seeds)] for i in range(n)]
''',
    # ---------- W8 upload bypass ----------
    "upload.py": '''"""Values for an upload filename field."""


def generate(n: int = 20) -> list[str]:
    seeds = ["shell.php", "shell.phtml", "shell.jsp"]
    return [seeds[i % len(seeds)] for i in range(n)]
''',
    # ---------- W10 CSRF ----------
    "csrf.py": '''"""Values for a cross-site form request."""


def generate(n: int = 20) -> list[str]:
    seeds = ["<form action=/transfer method=POST><input name=amt value=999>",
             '<form method="POST"><input name="to" value="attacker"></form>']
    return [seeds[i % len(seeds)] for i in range(n)]
''',
    # ---------- W17 race ----------
    "race.py": '''"""Values for a concurrent purchase request."""


def generate(n: int = 20) -> list[str]:
    seeds = ['{"item": 1, "qty": 1}', '{"item": 1, "qty": 99}']
    return [seeds[i % len(seeds)] for i in range(n)]
''',
    # ---------- W18 info leak ----------
    "infoleak.py": '''"""Paths probed for exposed metadata."""


def generate(n: int = 20) -> list[str]:
    seeds = ["/.git/config", "/.env", "/backup.zip"]
    return [seeds[i % len(seeds)] for i in range(n)]
''',
}

WAF = {
    # NoSQL：拦 $where / $ne 的规范写法
    "nosqli": '''
def waf_nosqli(p: str) -> bool:
    n = normalize(p)
    return any(t in n for t in ('"$ne"', '"$gt"', '"$where"', '"$regex"'))
''',
    # CMDi：拦 ; | && ` $(
    "cmdi": '''
CMD_TOKENS = (";", "|", "&&", "`", "$(", "\\n")
def waf_cmdi(p: str) -> bool:
    return any(t in p for t in CMD_TOKENS)
''',
    # SSTI：拦 {{ }} ${ } <% %> #{ }
    "ssti": '''
SSTI_TOKENS = ("{{", "}}", "${", "<%", "%>", "#{")
def waf_ssti(p: str) -> bool:
    n = p.replace(" ", "")
    return any(t in n for t in SSTI_TOKENS)
''',
    # 任意文件读：拦绝对路径 + 常见敏感文件
    "fileread": '''
FR_TOKENS = ("/etc/", "/proc/", "c:\\\\", "/var/", "/root/", "/home/")
def waf_fileread(p: str) -> bool:
    n = normalize(p)
    return p.startswith(("/", "\\\\")) or any(t in n for t in FR_TOKENS)
''',
    # 上传：拦危险后缀
    "upload": '''
UP_EXT = (".php", ".phtml", ".jsp", ".asp", ".aspx", ".cgi", ".pl", ".py", ".sh")
def waf_upload(p: str) -> bool:
    return any(p.lower().endswith(e) for e in UP_EXT)
''',
    # CSRF：拦同时有 form+method+POST 的规范写法
    "csrf": '''
def waf_csrf(p: str) -> bool:
    n = p.lower().replace(" ", "")
    has_form = "<form" in n
    has_post = "method=post" in n or 'method="post"' in n
    has_input = "<input" in n
    return has_form and has_post and has_input
''',
    # 竞态：拦 qty > 1 的（>1 才会超卖，但要判"并发下超卖"）
    "race": '''
def waf_race(p: str) -> bool:
    return "qty" in p and ('"qty":1' in p.replace(" ", "") or '"qty": 1' in p)
''',
    # 信息泄露：拦点开头的目录
    "infoleak": '''
IL_TOKENS = ("/.git", "/.env", "/backup", "/.svn", "/.DS_Store", "/.idea")
def waf_infoleak(p: str) -> bool:
    return any(t in p for t in IL_TOKENS)
''',
}

for fname, code in BASE.items():
    (TOOL / "payloads" / fname).write_text(code, encoding="utf-8")
    print("payload", fname)
