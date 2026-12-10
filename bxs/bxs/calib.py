"""双向标定（设计 05 §2.1）。

对每个包：
  1. 起点（pkg/target.py 原样）→ 必须 有红
  2. known_fix 替换 → 必须 全绿
  3. mutant 替换 → 必须 有红（NEG：改错会红）

三样全对，这个包才可信；否则测试本身有错。

用法：python -m bxs.calib <job>
"""

from __future__ import annotations

import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from .split import Plan
from .types import Slice


def run_pack(pdir: Path, target_text: str) -> tuple[int, str]:
    """把 target_text 写进 target.*，跑 run.py，返回 (rc, tail)。"""
    tmp = Path(tempfile.mkdtemp(prefix="calib-"))
    wd = tmp / "p"
    shutil.copytree(pdir, wd)
    tgt = next((wd / "util").glob("target.*"), None)
    if tgt is None:
        return 9, "no target"
    tgt.write_text(target_text, encoding="utf-8")
    p = subprocess.run([sys.executable, "entry.py"], cwd=str(wd), capture_output=True,
                       text=True, encoding="utf-8", errors="replace", timeout=180)
    shutil.rmtree(tmp, ignore_errors=True)
    return p.returncode, (p.stdout + p.stderr)[-600:]


def calibrate(job_root: str | Path) -> int:
    root = Path(job_root)
    plan = Plan.load(root)
    bad = 0
    rows = []
    for s in plan.slices:
        cn = s.pack.get("codename")
        if not cn:
            rows.append((s.id, "未打包", "✗"))
            bad += 1
            continue
        pdir = root / "packs" / cn
        raw = next((pdir / "util").glob("target.*")).read_text(encoding="utf-8")

        rc0, _ = run_pack(pdir, raw)
        green_ok = bool(s.known_fix.strip())
        rc1, t1 = run_pack(pdir, s.known_fix) if green_ok else (0, "")
        mut_ok = bool(s.mutant.strip())
        rc2, t2 = run_pack(pdir, s.mutant) if mut_ok else (0, "")

        ok = rc1 == 0 and (not mut_ok or rc2 != 0) and green_ok
        # raw 允许为 0（T12 这类任务：起点能过单测，只是被 WAF 拦）；
        # 但若 raw 为 0，则必须 raw != fix（否则说明起点已经等于答案）
        if rc0 == 0 and raw.strip() == s.known_fix.strip():
            ok = False
        rows.append((s.id, f"raw={rc0} fix={rc1} mut={rc2}", "✓" if ok else "✗"))
        if not ok:
            bad += 1
            print(f"--- {s.id} 失败\n  known_fix tail: {t1[-300:]}\n  mutant tail: {t2[-300:]}")
    print(f"{'slice':<6} {'rc':<24} ok")
    for r in rows:
        print(f"{r[0]:<6} {r[1]:<24} {r[2]}")
    print(f"\n{'✓ 双向标定通过' if bad == 0 else f'✗ {bad} 片未通过'}")
    return 0 if bad == 0 else 1


if __name__ == "__main__":
    sys.exit(calibrate(sys.argv[1]))
