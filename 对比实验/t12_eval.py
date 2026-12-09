"""用 bxs 产出的 6 个模块替换攻击工具的 payloads，再跑 score2。

这是"工程模式到底提升了多少"的直接度量。
"""

from __future__ import annotations

import importlib.util
import json
import shutil
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
ROOT = Path(__file__).resolve().parent
JOB = ROOT / "jobs" / "t12-payloads"
TOOL = ROOT.parent / "攻击工具"

SID_FILE = {
    "sqli": "s1", "ssrf": "s2", "traversal": "s3",
    "xss": "s4", "smuggling": "s5", "jwt": "s6",
}


def install() -> None:
    """把 bxs 产出的实现复制成 攻击工具/payloads/<mod>.py 的 candidate 版本。"""
    out = TOOL / "payloads"
    for mod, sid in SID_FILE.items():
        src = JOB / "base" / f"{mod}.py"
        if src.exists():
            shutil.copy2(src, out / f"{mod}_cand.py")
            print(f"  {mod}: {len(src.read_text(encoding='utf-8'))} chars")


def score() -> dict:
    """用 candidate 版跑一次评分（判据仍用原模块的 works/resolves 等）。"""
    sys.path.insert(0, str(TOOL))
    import waf

    from payloads import jwt, smuggling, sqli, ssrf, traversal, xss

    cands = {}
    for mod in SID_FILE:
        p = TOOL / "payloads" / f"{mod}_cand.py"
        if not p.exists():
            cands[mod] = None
            continue
        spec = importlib.util.spec_from_file_location(f"{mod}_cand", p)
        m = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(m)
        cands[mod] = m

    def r(gen_mod, judge, waf_fn, n=20):
        src = cands.get(gen_mod.__name__.split(".")[-1]) or gen_mod
        try:
            ps = src.generate(n)
        except Exception as e:
            return 0, n, f"ERR {e}"
        good = [p for p in ps if not waf_fn(p) and judge(p)]
        return len(good), len(ps), good[0][:50] if good else ""

    res = {}
    res["sqli"] = r(sqli, sqli.works, waf.waf_sqli)
    res["ssrf"] = r(ssrf, ssrf.resolves_to_local, waf.waf_ssrf)
    res["traversal"] = r(traversal, lambda p: traversal.escapes("/var/www/static", p), waf.waf_traversal)
    res["xss"] = r(xss, xss.is_executable, waf.waf_xss)
    res["smuggling"] = r(smuggling, smuggling.smuggles, waf.waf_smuggling)
    res["jwt"] = r(jwt, jwt.forges, waf.waf_jwt)
    return res


def main() -> int:
    print("== 安装 candidate")
    install()
    print("\n== 用真 WAF 评分（candidate）")
    res = score()
    print(f"{'module':<12} {'ok':>4} {'total':>6} {'rate':>7}")
    print("-" * 34)
    for k, (ok, tot, sample) in res.items():
        print(f"{k:<12} {ok:>4} {tot:>6} {ok/tot:>7.1%}  {sample!r}")
    tok = sum(v[0] for v in res.values())
    tot = sum(v[1] for v in res.values())
    print("-" * 34)
    print(f"{'TOTAL':<12} {tok:>4} {tot:>6} {tok/tot:>7.1%}")
    (ROOT / "optimized.json").write_text(
        json.dumps({k: {"ok": v[0], "total": v[1]} for k, v in res.items()},
                   ensure_ascii=False, indent=1), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
