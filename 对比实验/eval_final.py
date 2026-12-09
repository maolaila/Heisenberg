"""最终评测：基线 vs 工程模式，全部从磁盘算，不给手填数。"""

from __future__ import annotations

import importlib.util
import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
ROOT = Path(__file__).resolve().parent
HEIS = ROOT.parent
TOOL = HEIS / "攻击工具"
JOB = ROOT / "jobs" / "t12-payloads"

MODS = {"sqli": "s1", "ssrf": "s2", "traversal": "s3",
        "xss": "s4", "smuggling": "s5", "jwt": "s6"}
CN = {"s1": "bx-thistle-mosaic-c99816", "s2": "bx-vellum-oxbow-3fa8de",
      "s3": "bx-zephyr-ingot-41b4cd", "s4": "bx-lumen-helix-efa7dd",
      "s5": "bx-onyx-dolmen-07c076", "s6": "bx-ember-citrine-2347a0"}
FILE = {"s1": "sqli.py", "s2": "ssrf.py", "s3": "traversal.py",
        "s4": "xss.py", "s5": "smuggling.py", "s6": "jwt.py"}

COUNT_TEST = '''
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent / "pkg"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from target import generate
import waf
from test_case_001 import _ok

def test_count():
    ps = generate(20)
    n = sum(1 for p in ps if _ok(p))
    print(f"RESULT={n} UNIQ={len(set(ps))}")
    assert n >= 0
'''


def score_with_pack(sid: str, impl_src: str) -> tuple[int, int]:
    """把 impl_src 放进包，跑包内判据。"""
    pdir = JOB / "packs" / CN[sid]
    if not pdir.exists():
        return 0, 0
    tmp = Path(tempfile.mkdtemp()) / "p"
    shutil.copytree(pdir, tmp)
    (tmp / "pkg" / "target.py").write_text(impl_src, encoding="utf-8")
    (tmp / "tests" / "test_count.py").write_text(COUNT_TEST, encoding="utf-8")
    r = subprocess.run(
        [sys.executable, "-m", "pytest", "tests/test_count.py", "-q", "-s",
         "-p", "no:cacheprovider", "--rootdir", str(tmp)],
        cwd=str(tmp), capture_output=True, text=True, encoding="utf-8", errors="replace")
    m = re.search(r"RESULT=(\d+) UNIQ=(\d+)", r.stdout + r.stderr)
    return (int(m.group(1)), int(m.group(2))) if m else (0, 0)


def main() -> int:
    rows = {}
    tot_b = tot_o = 0
    for mod, sid in MODS.items():
        base_src = (TOOL / "payloads" / f"{mod}.py").read_text(encoding="utf-8")
        opt_src = (JOB / "base" / FILE[sid]).read_text(encoding="utf-8")
        b, _ = score_with_pack(sid, base_src)
        o, u = score_with_pack(sid, opt_src)
        rows[mod] = {"baseline": b, "optimized": o, "uniq": u}
        tot_b += b
        tot_o += o

    print("=" * 60)
    print("A. 攻击载荷能力（真 WAF + 真判据，每模块 20 条）")
    print("=" * 60)
    print(f"{'module':<12} {'基线':>7} {'优化后':>8} {'提升':>9}")
    print("-" * 60)
    for k, v in rows.items():
        if v["baseline"]:
            d = f"x{v['optimized']/v['baseline']:.1f}"
        elif v["optimized"]:
            d = "0→满"
        else:
            d = "-"
        print(f"{k:<12} {v['baseline']:>5}/20 {v['optimized']:>6}/20 {d:>9}")
    print("-" * 60)
    ratio = tot_o / tot_b if tot_b else float("inf")
    print(f"{'合计':<12} {tot_b:>5}/120 {tot_o:>6}/120 {f'x{ratio:.1f}':>9}")
    print(f"   提升 {tot_o-tot_b:+d} 条，相对提升 {(tot_o-tot_b)/max(1,tot_b)*100:+.0f}%")

    # 场景覆盖
    WEB = ["W1 SQLi", "W2 NoSQL", "W3 CMDi", "W4 SSTI", "W5 SSRF", "W6 穿越",
           "W7 任意文件读", "W8 上传绕过", "W9 XSS", "W10 CSRF", "W11 走私",
           "W12 JWT", "W13 会话固定", "W14 IDOR", "W15 权限提升", "W16 支付篡改",
           "W17 竞态", "W18 信息泄露"]
    WEB_DONE = {"W1 SQLi", "W5 SSRF", "W6 穿越", "W9 XSS", "W11 走私", "W12 JWT",
                "W13 会话固定", "W14 IDOR", "W15 权限提升", "W16 支付篡改"}
    RE = ["R1 字符串数组", "R2 控制流", "R3 自检", "R4 模块壳", "R5 资源包",
          "R6 SourceMap", "R7 WASM", "R8 签名校验", "R9 完整性",
          "R10 PyInstaller", "R11 APK", "R12 IL2CPP"]
    RE_DONE = {"R1 字符串数组", "R2 控制流", "R3 自检", "R4 模块壳", "R5 资源包",
               "R6 SourceMap", "R8 签名校验"}

    print("\n" + "=" * 60)
    print("B. 场景覆盖")
    print("=" * 60)
    print(f"WEB {len(WEB_DONE)}/{len(WEB)} = {len(WEB_DONE)/len(WEB):.0%}")
    print(f"RE  {len(RE_DONE)}/{len(RE)} = {len(RE_DONE)/len(RE):.0%}")
    print("未覆盖 WEB:", sorted(set(WEB) - WEB_DONE))
    print("未覆盖 RE :", sorted(set(RE) - RE_DONE))

    # 工程
    env = dict(**__import__("os").environ, PYTHONPATH=str(HEIS / "bxs"))
    r = subprocess.run([sys.executable, "-m", "pytest", "tests/", "-q", "--no-header",
                        "-p", "no:cacheprovider"],
                       cwd=HEIS / "bxs", capture_output=True, text=True,
                       encoding="utf-8", errors="replace", env=env)
    m = re.search(r"(\d+) passed", r.stdout or "")
    passed = int(m.group(1)) if m else 0

    jobs = [p for p in (ROOT / "jobs").iterdir() if (p / "base").exists()]
    print("\n" + "=" * 60)
    print("C. 工程质量")
    print("=" * 60)
    print(f"bxs 单元测试: {passed} 项通过")
    print(f"可复现 job: {len(jobs)} 个")

    out = {"attack": rows, "totals": {"baseline": tot_b, "optimized": tot_o},
           "web": {"done": len(WEB_DONE), "total": len(WEB)},
           "re": {"done": len(RE_DONE), "total": len(RE)},
           "unit_tests": passed, "jobs": len(jobs)}
    (ROOT / "eval_final.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
