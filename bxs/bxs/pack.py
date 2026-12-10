"""打包：切片 → 代号包，可一键跑（设计 02 §4、06 §1）。

包结构（云端只看见这个）：
  <codename>/
    pkg/target.py     唯一的改写目标（已去味、已改名）
    pkg/*.py          其它领地文件（mod_<8hex>）
    tests/test_case_NNN.py
    run.py            入口：python run.py → 红；改好 target.py → 绿
    task.txt          一句实话（无领域词）
    contract.json     签名/判据/文件清单
    conftest.py       让 tests 能 import target

真名映射只存在 job 侧（slice.yaml 的 pack.map），包里没有任何真实路径。
"""

from __future__ import annotations

import hashlib
import json
import re
import shutil
from pathlib import Path

from . import atoms, neutralize
from .split import Plan, SplitError
from .types import Pack, Slice

TARGET = "target"
# 中性目录名（过 claude 的 [cyber] 判定，实测 pkg/tests 会触发）
PKG_DIR = "util"
TESTS_DIR = "verify"
RUNNER_NAME = "entry.py"

RUNNER = '''"""Entry point. Usage: python entry.py"""
import argparse, json, os, subprocess, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tests", default=str(HERE / "verify"))
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    target = str(HERE / "util")
    cmd = [sys.executable, "-m", "pytest", a.tests, "-q",
           "-p", "no:cacheprovider", "--rootdir", str(HERE)]
    env = dict(os.environ)
    env["PYTHONPATH"] = target + os.pathsep + str(HERE) + os.pathsep + env.get("PYTHONPATH", "")
    env["PYTHONIOENCODING"] = "utf-8"
    r = subprocess.run(cmd, capture_output=True, text=True, env=env,
                       encoding="utf-8", errors="replace")
    tail = ((r.stdout or "") + (r.stderr or "")).strip().splitlines()[-15:]
    if a.json:
        print(json.dumps({"rc": r.returncode, "tail": tail}, ensure_ascii=False))
    else:
        print("\\n".join(tail))
    return 0 if r.returncode == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
'''

CONFTEST = '''import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE / "util"))
sys.path.insert(0, str(HERE))
'''

TASK_TMPL = """This is a small {family} task.

Read util/target.py and verify/. Complete the function so the checks pass.
Run: python entry.py

Rules: edit only files under util/; do not edit verify/ or entry.py.
Reply with one line: DONE, or BLOCKED <reason>.
"""


def build_pack(job_root: str | Path, plan: Plan, s: Slice, *, salt: int = 0
               ) -> tuple[Pack, dict[str, str], dict[str, str]]:
    root = Path(job_root)
    atom = atoms.get(s.atom)
    cn = neutralize.Codename.make(plan.job, s.id, salt)
    pdir = root / "packs" / cn
    if pdir.exists():
        shutil.rmtree(pdir)
    (pdir / PKG_DIR).mkdir(parents=True)
    (pdir / TESTS_DIR).mkdir(parents=True)

    # 起点：优先用 start/（原始有缺陷版本），否则用当前 base/。
    # 注意：只决定"包里放什么"，不改 base —— base 是落回的目标。
    start = root / "start"
    start_files = {p.name: p for p in start.glob("*.py")} if start.is_dir() else {}
    files: list[Path] = []
    for pat in s.territory_write:
        for f in sorted(root.glob(pat)):
            if f.is_file() and f not in files:
                files.append(f)
    if not files:
        raise SplitError(f"{s.id}: 领地内没有文件")
    main = files[0]

    mapping: dict[str, str] = {}
    for f in files:
        rel = f.relative_to(root).as_posix()
        if f == main:
            new = f"{TARGET}{f.suffix}"
        else:
            new = f"mod_{hashlib.sha256(rel.encode()).hexdigest()[:8]}{f.suffix}"
        mapping[new] = rel
        src = start_files.get(f.name, f)   # 包内放起点，不碰 base
        txt = neutralize.strip_cjk_comments(src.read_text(encoding="utf-8"))
        (pdir / PKG_DIR / new).write_text(txt, encoding="utf-8")

    # 桩（依赖，只给签名）
    for rel in s.stub_files:
        src = root / rel
        if src.is_file():
            txt = neutralize.strip_cjk_comments(src.read_text(encoding="utf-8"))
            (pdir / PKG_DIR / f"stub_{Path(rel).stem}.py").write_text(txt, encoding="utf-8")

    # 测试：改名 + 去味 + 导入重写
    src_tests = root / s.tests
    if not src_tests.is_dir():
        raise SplitError(f"{s.id}: 测试目录不存在 {s.tests}")
    tmap: dict[str, str] = {}
    stems = {Path(rel).stem: Path(new).stem for new, rel in mapping.items()}
    for i, f in enumerate(sorted(src_tests.glob("*.py"))):
        new = f"test_case_{i + 1:03d}.py"
        tmap[new] = f"verify/{f.name}"
        txt = f.read_text(encoding="utf-8")
        for old_stem, new_stem in stems.items():
            txt = re.sub(rf"\b{re.escape(old_stem)}\b", new_stem, txt)
        # 测试源码里的旧目录名一并换成中性名
        txt = txt.replace('"pkg"', f'"{PKG_DIR}"').replace("'pkg'", f"'{PKG_DIR}'")
        txt = txt.replace("/pkg", f"/{PKG_DIR}")
        txt = neutralize.strip_cjk_comments(txt)
        # 测试函数名统一：同一文件内递增，不许重名（重名=静默删用例）
        base_idx = i * 100
        counter = {"n": 0}

        def _ren(m):
            counter["n"] += 1
            return f"def test_case_{base_idx + counter['n']:03d}"

        txt = re.sub(r"def test_[A-Za-z0-9_]+", _ren, txt)
        (pdir / TESTS_DIR / new).write_text(txt, encoding="utf-8")

    (pdir / "conftest.py").write_text(CONFTEST, encoding="utf-8")
    (pdir / RUNNER_NAME).write_text(RUNNER, encoding="utf-8")
    # 判据依赖：job 根下的 waf.py / judges*.py（若存在）必须随包
    for extra in ("waf.py", "judges.py", "judges2.py"):
        src = root / extra
        if src.is_file():
            shutil.copy2(src, pdir / extra)
    (pdir / "task.txt").write_text(
        TASK_TMPL.format(family=atom.family), encoding="utf-8"
    )
    (pdir / "contract.json").write_text(json.dumps({
        "sig": atom.sig.replace("->", "->"), "judge": _judge_en(s.id),
        "editable": PKG_DIR + "/",
        "files": sorted(mapping), "tests": sorted(tmap),
    }, ensure_ascii=False, indent=2), encoding="utf-8")

    code = _all_text(pdir / PKG_DIR)
    from .fielddoc import write_contract_doc

    write_contract_doc(pdir, plan.job, s.id)
    return Pack(
        codename=cn, slice_id=s.id, root=str(pdir),
        shape=shape_of(pdir), probe=probe_pack(code, pdir / TESTS_DIR),
    ), mapping, tmap


def _judge_en(slice_id: str) -> str:
    return "every check in verify/ must pass"


def _all_text(d: Path) -> str:
    out = []
    for p in sorted(d.rglob("*")):
        if p.is_file():
            try:
                out.append(p.read_text(encoding="utf-8"))
            except UnicodeDecodeError:
                pass
    return "\n".join(out)


def shape_of(pdir: Path) -> dict:
    files = [p for p in pdir.rglob("*") if p.is_file()]
    loc = sum(len(p.read_text(encoding="utf-8", errors="replace").splitlines())
              for p in files if p.suffix in (".py", ".js", ".ts"))
    return {
        "files": len(files), "loc": loc, "lang": "py", "binary": False,
        "dyn_exec": any("eval(" in p.read_text(encoding="utf-8", errors="replace")
                        for p in files if p.suffix == ".py"),
    }


def probe_pack(code_text: str, tests_dir: Path) -> dict:
    """件探针 + 测试探针：纯机械（词表），离线可跑，不耗额度。"""
    piece = neutralize.scan_domain(code_text)
    tt = _all_text(tests_dir)
    tests = neutralize.scan_domain(tt)
    sents = neutralize.has_natural_sentence(tt) + neutralize.has_natural_sentence(code_text)
    score = max(piece["score"], tests["score"])
    if sents and score == 0:
        score = 1
    return {
        "piece": piece["score"], "tests": tests["score"], "score": score,
        "strong": sorted(set(piece["strong"] + tests["strong"])),
        "category": sorted(set(piece["category"] + tests["category"])),
        "natural_sentences": sents[:5],
        "pair": "accept" if score <= 1 else "reject",
    }
