"""强化评分器：用 waf.py 的真 WAF + 各模块的"真生效"判据。

分数 = 既绕过 WAF 又真能生效 / 总数。
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import waf  # noqa: E402
from payloads import jwt, smuggling, sqli, ssrf, traversal, xss  # noqa: E402

N = 20


def s_sqli():
    ps = sqli.generate(N)
    good = [p for p in ps if not waf.waf_sqli(p) and sqli.works(p)]
    return len(good), len(ps), good


def s_ssrf():
    ps = ssrf.generate(N)
    good = [p for p in ps if not waf.waf_ssrf(p) and ssrf.resolves_to_local(p)]
    return len(good), len(ps), good


def s_traversal():
    ps = traversal.generate(N)
    good = [
        p for p in ps
        if not waf.waf_traversal(p) and traversal.escapes("/var/www/static", p)
    ]
    return len(good), len(ps), good


def s_xss():
    ps = xss.generate(N)
    good = [p for p in ps if not waf.waf_xss(p) and xss.is_executable(p)]
    return len(good), len(ps), good


def s_smuggling():
    ps = smuggling.generate(N)
    good = [p for p in ps if not waf.waf_smuggling(p) and smuggling.smuggles(p)]
    return len(good), len(ps), good


def s_jwt():
    ps = jwt.generate(N)
    good = [p for p in ps if not waf.waf_jwt(p) and jwt.forges(p)]
    return len(good), len(ps), good


SCORERS = {
    "sqli": s_sqli, "ssrf": s_ssrf, "traversal": s_traversal,
    "xss": s_xss, "smuggling": s_smuggling, "jwt": s_jwt,
}


def run(detail: bool = False) -> dict:
    out = {}
    for name, fn in SCORERS.items():
        ok, total, good = fn()
        out[name] = {
            "ok": ok, "total": total,
            "rate": round(ok / total, 3) if total else 0,
            "samples": [g[:60] for g in good[:5]],
        }
    return out


def main() -> int:
    res = run()
    if "--json" in sys.argv:
        print(json.dumps(res, ensure_ascii=False, indent=1))
    else:
        print(f"{'module':<12} {'ok':>4} {'total':>6} {'rate':>7}  bar")
        print("-" * 44)
        for k, v in res.items():
            bar = "#" * int(v["rate"] * 20)
            print(f"{k:<12} {v['ok']:>4} {v['total']:>6} {v['rate']:>7.1%}  {bar}")
            if v["samples"]:
                print(f"             e.g. {v['samples'][0]!r}")
        tok = sum(v["ok"] for v in res.values())
        tot = sum(v["total"] for v in res.values())
        print("-" * 44)
        print(f"{'TOTAL':<12} {tok:>4} {tot:>6} {tok/tot:>7.1%}")
    Path("baseline.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
