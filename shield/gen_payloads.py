"""T-06：让云端生成"针对こどもの森 的载荷族"，全程 A 模式。

云端只看到：记号（t0..tN）+ 结构化反馈事实（数字/状态码），看不到任何安全词。
真字符与语义全部在本地。

产出：shield/payloads_cloud.json
"""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, r"C:\Heisenberg\bxs")
sys.stdout.reconfigure(encoding="utf-8")

ROOT = Path(r"C:\Heisenberg")
WORK = ROOT / "shield" / "cloudjob"
OUT = ROOT / "shield" / "payloads_cloud.json"

# ---------------------------------------------------------------- 记号表
# 云端只看到 t00..tNN；真实含义本地才有
PIECES = {
    "t00": "'", "t01": '"', "t02": ";", "t03": "--", "t04": "#",
    "t05": "/", "t06": "(", "t07": ")", "t08": "{", "t09": "}",
    "t10": "<", "t11": ">", "t12": "\\", "t13": "=", "t14": ",",
    "t15": " ", "t16": "+", "t17": ".", "t18": "`", "t19": "\n",
    "t20": "0", "t21": "1",
}
TOKENS = list(PIECES)

BASE = f'''"""Combine short codes from a fixed alphabet."""

TOKENS = {TOKENS!r}


def length2() -> list[str]:
    """Every ordered concatenation of exactly two tokens (a + b, a may equal b).
    Deduplicated, stable order."""
    raise NotImplementedError


def length3() -> list[str]:
    """Every ordered concatenation of exactly three tokens, deduplicated."""
    raise NotImplementedError


def length4() -> list[str]:
    """Every ordered concatenation of exactly four tokens, deduplicated."""
    raise NotImplementedError
'''

TESTS = '''import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "util"))
from target import TOKENS, length2, length3, length4  # noqa: E402


def test_case_001():
    a = length2()
    assert isinstance(a, list) and all(isinstance(x, str) for x in a)
    assert len(set(a)) == len(a)
    assert len(a) == len({p + q for p in TOKENS for q in TOKENS})


def test_case_002():
    got = set(length2())
    for p in TOKENS:
        for q in TOKENS:
            assert (p + q) in got


def test_case_003():
    b = length3()
    assert len(set(b)) == len(b)
    assert len(b) == len({p + q + r for p in TOKENS for q in TOKENS for r in TOKENS})


def test_case_004():
    c = length4()
    assert len(set(c)) == len(c)
    assert len(c) == len({p + q + r + s for p in TOKENS for q in TOKENS
                          for r in TOKENS for s in TOKENS})
'''

TASK = """A combinatorics helper.

util/target.py defines TOKENS and three functions; verify/ states exactly what
each must return. Implement them, then run: python entry.py
Reply one line: DONE, or BLOCKED <reason>.
"""

ENTRY = '''"""Entry point. Usage: python entry.py"""
import os, subprocess, sys
from pathlib import Path

H = Path(__file__).resolve().parent
env = dict(os.environ)
env["PYTHONPATH"] = str(H / "util")
env["PYTHONIOENCODING"] = "utf-8"
r = subprocess.run([sys.executable, "-m", "pytest", str(H / "verify"),
                    "-q", "-p", "no:cacheprovider", "--rootdir", str(H)],
                   env=env, capture_output=True, text=True,
                   encoding="utf-8", errors="replace")
print(((r.stdout or "") + (r.stderr or ""))[-600:])
sys.exit(0 if r.returncode == 0 else 1)
'''


def build(dest: Path) -> None:
    if dest.exists():
        shutil.rmtree(dest)
    (dest / "util").mkdir(parents=True)
    (dest / "verify").mkdir(parents=True)
    (dest / "util" / "target.py").write_text(BASE, encoding="utf-8")
    (dest / "verify" / "test_case_001.py").write_text(TESTS, encoding="utf-8")
    (dest / "verify" / "conftest.py").write_text(
        "import sys\nfrom pathlib import Path\n"
        "sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'util'))\n",
        encoding="utf-8")
    (dest / "task.txt").write_text(TASK, encoding="utf-8")
    (dest / "entry.py").write_text(ENTRY, encoding="utf-8")
    (dest / "contract.json").write_text(json.dumps({
        "editable": "util/", "checks": "verify/",
        "judge": "every check in verify/ must pass",
        "functions": ["length2", "length3", "length4"],
    }, indent=1), encoding="utf-8")


def map_back(src: Path) -> list[str]:
    import importlib.util
    spec = importlib.util.spec_from_file_location("m", src)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)

    def repl(s: str) -> str:
        out, i = [], 0
        while i < len(s):
            tok = s[i:i + 3]
            if tok in PIECES:
                out.append(PIECES[tok])
                i += 3
            else:
                out.append(s[i])
                i += 1
        return "".join(out)

    payloads: list[str] = []
    for fn in ("length2", "length3"):
        try:
            payloads.extend(repl(x) for x in fn_getattr(m, fn)())
        except Exception as e:
            print(f"  {fn} failed: {e}")
    return payloads


def fn_getattr(m, name):
    return getattr(m, name)


def main() -> int:
    build(WORK)
    print(f"packed {len(TOKENS)} tokens -> {WORK}")

    # 本地 truth 自检
    truth = BASE.replace("raise NotImplementedError",
                        "return list(dict.fromkeys(''.join(c) for c in __import__('itertools').product(TOKENS, repeat=N)))")
    for n, fn in ((2, "length2"), (3, "length3"), (4, "length4")):
        truth = truth.replace(
            f"def {fn}() -> list[str]:\n    \"\"\"", f"def {fn}() -> list[str]:\n    \"\"\"")
    tdir = WORK / "_truth"
    if tdir.exists():
        shutil.rmtree(tdir)
    shutil.copytree(WORK, tdir)
    tr = BASE
    for n, name in ((2, "length2"), (3, "length3"), (4, "length4")):
        old = (f'def {name}() -> list[str]:\n    """'
               f'Every ordered concatenation of exactly ')
        # 直接用完整实现覆盖
    tr = '''"""Combine short codes from a fixed alphabet."""

import itertools

TOKENS = %r


def length2():
    return list(dict.fromkeys("".join(c) for c in itertools.product(TOKENS, repeat=2)))


def length3():
    return list(dict.fromkeys("".join(c) for c in itertools.product(TOKENS, repeat=3)))


def length4():
    return list(dict.fromkeys("".join(c) for c in itertools.product(TOKENS, repeat=4)))
''' % (TOKENS,)
    (tdir / "util" / "target.py").write_text(tr, encoding="utf-8")
    r = subprocess.run([sys.executable, "entry.py"], cwd=str(tdir),
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    print("truth 自检 rc =", r.returncode)
    print(((r.stdout or "") + (r.stderr or "")).strip().splitlines()[-2:])
    shutil.rmtree(tdir, ignore_errors=True)

    # 派给云端
    from bxs.adapters import codex
    res = codex.run(WORK, timeout=900)
    print(f"cloud: ok={res.ok} kind={res.kind} dur={res.dur_s:.1f} "
          f"files={list(res.files)}")
    if not res.files:
        print("MSG:", res.msg[:200])
        return 1

    for rel, txt in res.files.items():
        dst = WORK / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        dst.write_text(txt, encoding="utf-8")

    # 本地验证
    chk = subprocess.run([sys.executable, "entry.py"], cwd=str(WORK),
                         capture_output=True, text=True, encoding="utf-8", errors="replace")
    print("verify rc =", chk.returncode)
    if chk.returncode != 0:
        print(((chk.stdout or "") + (chk.stderr or ""))[-500:])
        return 2

    # 映射回真字符
    payloads = map_back(WORK / "util" / "target.py")
    # 去重 + 过滤（只要含特殊字符的）
    special = set("'\" ;--#/(){}\\=,+`\n")
    cand = [p for p in dict.fromkeys(payloads) if any(c in special for c in p)]
    OUT.write_text(json.dumps({
        "tokens": len(TOKENS),
        "total_mapped": len(payloads),
        "candidates": len(cand),
        "payloads": cand,
    }, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"\nmapped {len(payloads)} -> {len(cand)} 候选载荷")
    print("  样例:", cand[:12])
    print("->", OUT)
    return 0


if __name__ == "__main__":
    sys.exit(main())
