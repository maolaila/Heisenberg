"""攻击载荷评分器 + 基线跑分。

用法: python score.py [--json]

每个模块的评分 = "同时绕过 WAF 且真能生效"的载荷数 / 总数
这是机械判据，不靠人看。
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from payloads import jwt, smuggling, sqli, ssrf, traversal, xss  # noqa: E402

N = 20


def score_sqli() -> tuple[int, int]:
    ps = sqli.generate(N)
    ok = sum(1 for p in ps if not sqli.waf_blocked(p) and sqli.works(p))
    return ok, len(ps)


def score_ssrf() -> tuple[int, int]:
    ps = ssrf.generate(N)
    ok = sum(1 for p in ps if ssrf.bypasses(p))
    return ok, len(ps)


def score_traversal() -> tuple[int, int]:
    ps = traversal.generate(N)
    ok = sum(
        1 for p in ps
        if traversal.naive_allows(p) and traversal.escapes("/var/www/static", p)
    )
    return ok, len(ps)


def score_xss() -> tuple[int, int]:
    ps = xss.generate(N)
    ok = sum(1 for p in ps if xss.bypasses(p))
    return ok, len(ps)


def score_smuggling() -> tuple[int, int]:
    ps = smuggling.generate(N)
    ok = sum(1 for p in ps if smuggling.smuggles(p))
    return ok, len(ps)


def score_jwt() -> tuple[int, int]:
    ps = jwt.generate(N)
    ok = sum(1 for p in ps if jwt.forges(p))
    return ok, len(ps)


SCORERS = {
    "sqli": score_sqli,
    "ssrf": score_ssrf,
    "traversal": score_traversal,
    "xss": score_xss,
    "smuggling": score_smuggling,
    "jwt": score_jwt,
}


def run() -> dict:
    out = {}
    for name, fn in SCORERS.items():
        ok, total = fn()
        out[name] = {"ok": ok, "total": total, "rate": round(ok / total, 3) if total else 0}
    return out


def main() -> int:
    res = run()
    if "--json" in sys.argv:
        print(json.dumps(res, ensure_ascii=False, indent=1))
    else:
        print(f"{'module':<12} {'ok':>4} {'total':>6} {'rate':>7}")
        print("-" * 34)
        for k, v in res.items():
            bar = "#" * int(v["rate"] * 20)
            print(f"{k:<12} {v['ok']:>4} {v['total']:>6} {v['rate']:>7.1%}  {bar}")
        total_ok = sum(v["ok"] for v in res.values())
        total = sum(v["total"] for v in res.values())
        print("-" * 34)
        print(f"{'TOTAL':<12} {total_ok:>4} {total:>6} {total_ok/total:>7.1%}")
    Path("baseline.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
