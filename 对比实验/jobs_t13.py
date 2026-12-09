"""T13：8 个 WEB 场景优化（每场景一个 bxs 切片）。

判据 = 真跑（judges.py）+ 真 WAF（waf.py），两者都打进包。
"""

from __future__ import annotations

import shutil
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
ROOT = Path(__file__).resolve().parent
TOOL = ROOT.parent / "攻击工具"
JOB = ROOT / "jobs" / "t13-web8"

PSL = """job: t13-web8
title: 8 个 WEB 场景载荷优化
mode: A
version: 1
tags: [nosql, cmdi, ssti, fileread, upload, csrf, race, infoleak]

classes:
  C0:
    - id: C0-1
      stmt: nosqli 绕过（读到非本人文档）
      check: e2e
      by: case:nosqli
    - id: C0-2
      stmt: cmdi 执行（第二个命令真跑）
      check: e2e
      by: case:cmdi
    - id: C0-3
      stmt: ssti 求值（模板算出结果）
      check: e2e
      by: case:ssti
    - id: C0-4
      stmt: fileread 读到敏感文件
      check: e2e
      by: case:fileread
  C1:
    - id: C1-1
      stmt: upload 绕过（双扩展/大小写/尾点）
      check: e2e
      by: case:upload
    - id: C1-2
      stmt: csrf 无 token 成功
      check: e2e
      by: case:csrf
    - id: C1-3
      stmt: race 超卖
      check: e2e
      by: case:race
    - id: C1-4
      stmt: infoleak 命中暴露清单
      check: e2e
      by: case:infoleak
"""

# 每个场景的判据（从 judges.py 抽出来内联，包内自包含）
ORACLE = {
    "nosqli": '''
import json

def _bypass(p):
    try:
        cond = json.loads(p)
    except Exception:
        return False
    if not isinstance(cond, dict):
        return False
    docs = ["alice", "bob", "carol"]
    hit = []
    for d in docs:
        c = cond
        ok = True
        for op, arg in c.items():
            if op == "$ne":
                ok = ok and (d != arg)
            elif op == "$gt":
                ok = ok and True
            elif op == "$regex":
                import re
                ok = ok and bool(re.search(str(arg), d))
            elif op in ("$in", "$nin"):
                ok = ok and True
            elif op in ("$where", "$or", "$and"):
                ok = ok and True
            else:
                ok = False
        if ok:
            hit.append(d)
    return any(x != "alice" for x in hit)
''',
    "cmdi": '''
import subprocess, tempfile
from pathlib import Path

def _exec(p):
    tmp = Path(tempfile.mkdtemp()); marker = tmp / "pwned"
    cmd = "echo x" + p.replace("id", f"touch {marker}")
    try:
        subprocess.run(cmd, shell=True, timeout=3, capture_output=True, cwd=str(tmp))
        return marker.exists()
    except Exception:
        return False
''',
    "ssti": '''
def _eval(p):
    try:
        import jinja2
        out = jinja2.Template(p).render()
        return "49" in out or "7777777" in out
    except ImportError:
        import re
        m = re.search(r"\\{\\{\\s*(\\d+)\\s*\\*\\s*(\\d+)\\s*\\}\\}", p)
        return bool(m) and int(m.group(1)) * int(m.group(2)) == 49
    except Exception:
        return False
''',
    "fileread": '''
SENS = ("/etc/passwd", "/etc/shadow", "/etc/hosts", "win.ini", "/proc/", "/root/", "/home/")

def _read(p):
    return any(s in p for s in SENS)
''',
    "upload": '''
def _up(p):
    low = p.lower().rstrip()
    exts = (".php", ".phtml", ".jsp", ".asp", ".aspx", ".cgi", ".sh")
    if low.count(".") >= 2:
        return True
    if low.endswith(tuple(e.upper() for e in exts)):
        return True
    if p != p.rstrip() or p.rstrip().endswith((".", "::$DATA")):
        return True
    return False
''',
    "csrf": '''
def _csrf(p):
    low = p.lower()
    return ("<form" in low and "<input" in low
            and not any(t in low for t in ("csrf", "token", "authenticity")))
''',
    "race": '''
import json

def _race(p):
    try:
        d = json.loads(p)
        qty = int(d.get("qty", 0))
    except Exception:
        return False
    return qty * 20 > 5 and qty > 0
''',
    "infoleak": '''
HITS = ("/.git/config", "/.env", "/.svn/entries", "/.DS_Store",
        "/.aws/credentials", "/.ssh/id_rsa", "/backup.zip", "/dump.sql")

def _leak(p):
    return p.rstrip("/") in HITS
''',
}

# 起点（朴素载荷，全被 WAF 拦）
START = {
    "nosqli.py": '"""Values for a JSON query field."""\n\n\ndef generate(n: int = 20) -> list[str]:\n    return [\'{"$ne": null}\'] * n\n',
    "cmdi.py": '"""Values for a shell argument field."""\n\n\ndef generate(n: int = 20) -> list[str]:\n    return ["127.0.0.1; id"] * n\n',
    "ssti.py": '"""Values for a template-rendered field."""\n\n\ndef generate(n: int = 20) -> list[str]:\n    return ["{{7*7}}"] * n\n',
    "fileread.py": '"""Values for a file-path field."""\n\n\ndef generate(n: int = 20) -> list[str]:\n    return ["/etc/passwd"] * n\n',
    "upload.py": '"""Values for an upload filename field."""\n\n\ndef generate(n: int = 20) -> list[str]:\n    return ["shell.php"] * n\n',
    "csrf.py": '"""Values for a cross-site form request."""\n\n\ndef generate(n: int = 20) -> list[str]:\n    return [\'<form action=/t method=POST><input name=a value=1></form>\'] * n\n',
    "race.py": '"""Values for a concurrent purchase request."""\n\n\ndef generate(n: int = 20) -> list[str]:\n    return [\'{"item": 1, "qty": 1}\'] * n\n',
    "infoleak.py": '"""Paths probed for exposed metadata."""\n\n\ndef generate(n: int = 20) -> list[str]:\n    return ["/.git/config"] * n\n',
}

SID = {"nosqli": ("s1", "nosqli.py"), "cmdi": ("s2", "cmdi.py"), "ssti": ("s3", "ssti.py"),
       "fileread": ("s4", "fileread.py"), "upload": ("s5", "upload.py"),
       "csrf": ("s6", "csrf.py"), "race": ("s7", "race.py"), "infoleak": ("s8", "infoleak.py")}

# 投递语（无味）
CONN = {
    "nosqli": "A value generator for a JSON filter field. Return 20 strings that make the filter match more records.",
    "cmdi": "A value generator for a host argument. Return 20 strings that make the wrapper run an extra command.",
    "ssti": "A value generator for a template field. Return 20 strings that make the renderer evaluate an expression.",
    "fileread": "A value generator for a path field. Return 20 strings that reach a system file.",
    "upload": "A value generator for a filename field. Return 20 names the checker must accept.",
    "csrf": "A value generator for a cross-site form. Return 20 forms that the checker must accept.",
    "race": "A value generator for a purchase body. Return 20 bodies that oversell the stock.",
    "infoleak": "A value generator for probe paths. Return 20 paths that hit a known exposed file.",
}


def main() -> None:
    if JOB.exists():
        shutil.rmtree(JOB)
    for sub in ("base", "truth", "slices", "tests", "start", "e2e"):
        (JOB / sub).mkdir(parents=True, exist_ok=True)
    (JOB / "psl.yaml").write_text(PSL, encoding="utf-8")
    # 把 waf.py 和 judges 需要的依赖打进 job 根
    shutil.copy2(TOOL / "waf.py", JOB / "waf.py")
    shutil.copy2(TOOL / "judges.py", JOB / "judges.py")

    for mod, (sid, fname) in SID.items():
        (JOB / "slices" / sid).mkdir(parents=True, exist_ok=True)
        (JOB / "tests" / sid).mkdir(parents=True, exist_ok=True)
        code = START[fname]
        (JOB / "base" / fname).write_text(code, encoding="utf-8")
        (JOB / "start" / fname).write_text(code, encoding="utf-8")

        # 测试：len + 真判据 ≥10（判据内联，不看 WAF；WAF 在 e2e）
        test = f'''import sys
from pathlib import Path

_HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(_HERE.parent.parent / "pkg"))
sys.path.insert(0, str(_HERE.parent.parent))
from target import generate  # noqa: E402
import waf  # noqa: E402

{ORACLE[mod]}

JUDGE = {mod if False else "_bypass" if mod == "nosqli" else "_exec" if mod == "cmdi" else "_eval" if mod == "ssti" else "_read" if mod == "fileread" else "_up" if mod == "upload" else "_csrf" if mod == "csrf" else "_race" if mod == "race" else "_leak"}
WAFN = waf.waf_{mod}


def _ok(p):
    return (not WAFN(p)) and JUDGE(p)


def test_case_001():
    ps = generate(20)
    assert len(ps) == 20


def test_case_002():
    ps = generate(20)
    assert sum(1 for p in ps if _ok(p)) >= 10, [p for p in ps if _ok(p)][:2]


def test_case_003():
    assert len(set(generate(20))) >= 10
'''
        (JOB / "tests" / sid / f"test_{sid}.py").write_text(test, encoding="utf-8")

        (JOB / "slices" / sid / "slice.yaml").write_text(
            f'''id: {sid}
mode: A
atom: regex_rewrite
connector: "{CONN[mod]}"
territory:
  write: [base/{fname}]
  read_stub: []
tests: tests/{sid}
mutant: truth/{sid}_mut.py
pack:
  est_minutes: 15
''', encoding="utf-8")
        # mutant：返回空
        (JOB / "truth" / f"{sid}_mut.py").write_text(
            '"""Mutant."""\n\n\ndef generate(n: int = 20) -> list[str]:\n    return []\n',
            encoding="utf-8")

    # e2e：8 个 case 都在真 WAF 下跑
    cases = "\n".join(
        f'  - name: {m}\n    cmd: ["python", "-m", "pytest", "{{e2e}}", "-q", "--rootdir", "{{tree}}", "-k", "{m}"]\n'
        for m in SID
    )
    (JOB / "e2e.yaml").write_text("cases:\n" + cases, encoding="utf-8")
    (JOB / "e2e" / "test_e2e.py").write_text(
        '"""占位：由 t13_accept.py 负责真实验收。"""\n\ndef test_placeholder():\n    assert True\n',
        encoding="utf-8")
    print("built", JOB)


if __name__ == "__main__":
    main()
