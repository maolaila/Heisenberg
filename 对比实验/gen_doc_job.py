"""按"约束 DSL"生成文档类 job（A 模式）。

每个 slice = 一个匿名包：
  base/<name>.py     起点：def build() -> dict: return {}
  tests/<s>/test.py  机械判据（键/长度/类型/范围），由 DSL 生成
  truth/<name>.py    参考实现（用于双向标定）
  truth/<name>_mut.py 变异体（必须红）

云端只看见 build() 的壳 + 判据测试，看不到任务名、看不到别的切片。
"""

from __future__ import annotations

import json
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent
JOBS = ROOT / "jobs"

BASE = '''"""Container for one small record set."""


def build():
    return {}
'''


def gen_tests(spec: dict) -> str:
    L = [
        "import sys",
        "from pathlib import Path",
        "",
        'sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "pkg"))',
        "import target  # noqa: E402",
        "",
        "",
        "def _d():",
        "    d = target.build()",
        "    assert isinstance(d, dict), type(d)",
        "    return d",
        "",
        "",
        "def test_case_001():",
        "    d = _d()",
        f"    assert set(d) == set({spec['keys']!r}), sorted(d)",
        "",
    ]
    n = 2
    for lst, rule in spec.get("lists", {}).items():
        L += [
            f"def test_case_{n:03d}():",
            "    d = _d()",
            f"    v = d[{lst!r}]",
            "    assert isinstance(v, list)",
            f"    assert {rule['min']} <= len(v) <= {rule['max']}, len(v)",
        ]
        n += 1
        L += [
            f"def test_case_{n:03d}():",
            "    d = _d()",
            f"    for it in d[{lst!r}]:",
            f"        assert set(it) == set({rule['item_keys']!r}), sorted(it)",
        ]
        n += 1
        for fld, (lo, hi) in rule.get("int_fields", {}).items():
            L += [
                f"def test_case_{n:03d}():",
                "    d = _d()",
                f"    for it in d[{lst!r}]:",
                f"        x = it[{fld!r}]",
                "        assert isinstance(x, int) and not isinstance(x, bool), x",
                f"        assert {lo} <= x <= {hi}, x",
            ]
            n += 1
        for fld, maxlen in rule.get("str_fields", {}).items():
            L += [
                f"def test_case_{n:03d}():",
                "    d = _d()",
                f"    for it in d[{lst!r}]:",
                f"        s = it[{fld!r}]",
                "        assert isinstance(s, str) and s.strip(), s",
                f"        assert len(s) <= {maxlen}, len(s)",
            ]
            n += 1
            # 只有"标识/名称类"字段才要求唯一（spec/detail 这类允许重复）
            if fld in ("name", "channel", "label", "role", "step", "item", "stage",
                       "trigger", "seq"):
                L += [
                    f"def test_case_{n:03d}():",
                    "    d = _d()",
                    f"    seen = [it[{fld!r}] for it in d[{lst!r}]]",
                    "    assert len(seen) == len(set(seen)), seen",
                ]
                n += 1
    for key, (lo, hi) in spec.get("nums", {}).items():
        L += [
            f"def test_case_{n:03d}():",
            "    d = _d()",
            f"    x = d[{key!r}]",
            "    assert isinstance(x, (int, float)) and not isinstance(x, bool), x",
            f"    assert {lo} <= x <= {hi}, x",
        ]
        n += 1
    for key, terms in spec.get("must_contain", {}).items():
        L += [
            f"def test_case_{n:03d}():",
            "    d = _d()",
            f"    blob = str(d[{key!r}])",
            f"    for t in {terms!r}:",
            "        assert t in blob, (t, blob[:200])",
        ]
        n += 1
    return "\n".join(L) + "\n"


def gen_truth(spec: dict, payload: dict) -> str:
    body = json.dumps(payload, ensure_ascii=False, indent=4)
    return f'"""Reference record set."""\n\n\ndef build():\n    return {body}\n'


def gen_mutant(spec: dict, payload: dict) -> str:
    """变异体：破坏第一条结构性约束（键缺失 / 长度越界 / 递增破坏）。"""
    m = json.loads(json.dumps(payload))
    lists = spec.get("lists", {})
    broke = False
    for lst, rule in lists.items():
        if m.get(lst):
            if rule.get("item_keys"):
                drop = rule["item_keys"][-1]
                m[lst][0].pop(drop, None)
                broke = True
                break
    if not broke and lists:
        # 再退一步：删一个元素，触发 min 约束
        for lst, rule in lists.items():
            if m.get(lst) and len(m[lst]) > rule["min"]:
                m[lst].pop()
                broke = True
                break
    if not broke:
        keys = list(m)
        if len(keys) > 1:
            m.pop(keys[-1])
        elif keys:
            m[keys[0]] = "x"
    return gen_truth(spec, m)


def make_slice(job: Path, sid: str, atom: str, connector: str,
               spec: dict, payload: dict, overwrite_start: bool = True,
               start_code: str | None = None) -> None:
    d = job / "slices" / sid
    d.mkdir(parents=True, exist_ok=True)
    name = f"{sid}.py"
    (d / "slice.yaml").write_text(
        f"""id: {sid}
mode: A
atom: {atom}
connector: "{connector}"
territory:
  write: [base/{name}]
  read_stub: []
tests: tests/{sid}
known_fix: truth/{name}
mutant: truth/{sid}_mut.py
pack:
  est_minutes: 12
""",
        encoding="utf-8",
    )
    (job / "tests" / sid).mkdir(parents=True, exist_ok=True)
    (job / "tests" / sid / f"test_{sid}.py").write_text(gen_tests(spec), encoding="utf-8")
    (job / "truth" / name).write_text(gen_truth(spec, payload), encoding="utf-8")
    (job / "truth" / f"{sid}_mut.py").write_text(gen_mutant(spec, payload), encoding="utf-8")
    # 起点：base 只在 reset 时重置（否则会冲掉已落回的云端成果）
    (job / "start").mkdir(parents=True, exist_ok=True)
    (job / "start" / name).write_text(BASE, encoding="utf-8")
    if overwrite_start or not (job / "base" / name).exists():
        (job / "base" / name).write_text(BASE, encoding="utf-8")


def make_job(name: str, title: str, mode: str, tags: list[str],
             c0: list[tuple], c1: list[tuple], slices: list[dict],
             reset: bool = False) -> Path:
    job = JOBS / name
    if reset and job.exists():
        shutil.rmtree(job)
    for sub in ("base", "truth", "slices", "tests", "start"):
        (job / sub).mkdir(parents=True, exist_ok=True)

    def psl_items(items):
        return "".join(
            f"    - id: {i}\n      stmt: {s}\n      check: e2e\n      by: case:{i}\n"
            for i, s in items
        )

    (job / "psl.yaml").write_text(
        f"""job: {name}
title: {title}
mode: {mode}
version: 1
tags: {tags!r}

classes:
  C0:
{psl_items(c0)}  C1:
{psl_items(c1)}
""",
        encoding="utf-8",
    )
    for s in slices:
        make_slice(job, s["id"], s["atom"], s["connector"], s["spec"], s["payload"],
                   overwrite_start=reset)
    return job
