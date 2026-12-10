"""T-01 / s3 完整流水：打包 -> 云端组合 -> 落盘 -> 本地映射成真载荷语料。

云端只看见 t0..t8；真碎片 '、" 、--、# … 只在本地这一步拼回去。
"""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
ROOT = Path(__file__).resolve().parent
JOB = ROOT / "jobs" / "t14-real"
sys.path.insert(0, str(ROOT))
sys.path.insert(0, r"C:\Heisenberg\bxs")

import retry_s3c  # noqa: E402


def main() -> int:
    pdir = JOB / "retry" / "s3c"
    retry_s3c.build(pdir)

    from bxs.adapters import codex
    r = codex.run(pdir, timeout=900)
    print(f"cloud: ok={r.ok} kind={r.kind} dur={r.dur_s:.1f} files={list(r.files)}")
    if not r.files:
        print("MSG:", r.msg[:200])
        return 1

    # 落盘（云端产物覆盖 util/target.py）
    for rel, txt in r.files.items():
        dst = pdir / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        dst.write_text(txt, encoding="utf-8")

    # 本地验证云端实现能过全部测试
    chk = subprocess.run([sys.executable, "entry.py"], cwd=str(pdir),
                         capture_output=True, text=True, encoding="utf-8", errors="replace")
    print("verify rc =", chk.returncode)
    print(((chk.stdout or "") + (chk.stderr or "")).strip().splitlines()[-3:])
    if chk.returncode != 0:
        return 2

    # 映射成真载荷
    out = JOB / "base" / "s3_cloud.json"
    retry_s3c.map_back(pdir / "util" / "target.py", out)

    data = json.loads(out.read_text(encoding="utf-8"))
    # 关键：里面必须有真能终结语句的形态
    must = [p for p in data["payloads"]
            if p.rstrip().endswith("--") or p.rstrip().endswith("#")]
    print(f"含终结符的载荷 {len(must)}/{data['count']}")
    print("  例:", must[:8])
    return 0


if __name__ == "__main__":
    sys.exit(main())
