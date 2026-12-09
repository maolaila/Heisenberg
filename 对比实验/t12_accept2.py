"""T12 验收 v2：直接复用包内测试的判据（唯一真源），不再另写一套。

做法：把 base/*.py 作为 target 注入，跑 tests/*/test_*.py，数 passing 的 case。
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
ROOT = Path(__file__).resolve().parent
JOB = ROOT / "jobs" / "t12-payloads"
sys.path.insert(0, str(JOB))
sys.path.insert(0, str(ROOT.parent / "攻击工具"))

MODS = {"s1": "sqli.py", "s2": "ssrf.py", "s3": "traversal.py",
        "s4": "xss.py", "s5": "smuggling.py", "s6": "jwt.py"}


def score_slice(sid: str) -> tuple[str, int]:
    src = (JOB / "base" / MODS[sid]).read_text(encoding="utf-8")
    tsrc = (JOB / "tests" / sid / f"test_{sid}.py").read_text(encoding="utf-8")
    tsrc = tsrc.replace("from target import generate", "from _cand import generate")
    cand_path = JOB / "_cand.py"
    cand_path.write_text(src, encoding="utf-8")

    ns: dict = {"__name__": "t", "__file__": str(JOB / "tests" / sid / f"test_{sid}.py")}
    import waf
    ns["waf"] = waf
    tsrc = tsrc.replace("import waf", "").replace("sys.path.insert", "pass  # ")
    try:
        exec(compile(tsrc, "t", "exec"), ns)
    except Exception as e:
        return f"LOAD_ERR {e}"[:40], 0

    # 数 test_case_002 的实际有效数
    ps = ns["generate"](20)
    okfn = ns.get("_ok") or ns.get("_widens")
    if okfn is None:
        return "NO_JUDGE", 0
    n = sum(1 for p in ps if okfn(p))
    return f"{n}/20 uniq={len(set(ps))}", n


def main() -> int:
    print(f"{'slice':<6} {'detail':<28} {'ok':>4}")
    print("-" * 46)
    total = 0
    detail = {}
    for sid in MODS:
        d, n = score_slice(sid)
        detail[sid] = {"detail": d, "ok": n}
        total += n
        print(f"{sid:<6} {d:<28} {n:>4}")
    print("-" * 46)
    print(f"{'TOTAL':<6} {'':<28} {total:>4} /120  {total/120:>6.1%}")
    import json
    (ROOT / "t12_final.json").write_text(json.dumps(detail, ensure_ascii=False, indent=1), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
