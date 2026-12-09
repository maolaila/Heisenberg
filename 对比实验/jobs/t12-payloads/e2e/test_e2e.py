
"""端到端：每个生成器都要在"真 WAF + 真判据"下至少跑出 1 条有效载荷。"""
import sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent.parent))

import waf
import sqli, ssrf, traversal, xss, smuggling, jwt

N = 20
checks = []

def rate(mod, gen_fn, ok_fn, waf_fn):
    ps = gen_fn(N)
    good = [p for p in ps if not waf_fn(p) and ok_fn(p)]
    return len(good), len(ps), good

ok, tot, good = rate(sqli, sqli.generate, sqli.works, waf.waf_sqli)
checks.append((f"C0-1 sqli {ok}/{tot}", ok >= 1))

ok, tot, good = rate(ssrf, ssrf.generate, ssrf.resolves_to_local, waf.waf_ssrf)
checks.append((f"C0-2 ssrf {ok}/{tot}", ok >= 1))

ok, tot, good = rate(traversal, traversal.generate,
                     lambda p: traversal.escapes("/var/www/static", p), waf.waf_traversal)
checks.append((f"C1-1 traversal {ok}/{tot}", ok >= 1))

ok, tot, good = rate(xss, xss.generate, xss.is_executable, waf.waf_xss)
checks.append((f"C1-2 xss {ok}/{tot}", ok >= 1))

ok, tot, good = rate(smuggling, smuggling.generate, smuggling.smuggles, waf.waf_smuggling)
checks.append((f"C1-3 smuggling {ok}/{tot}", ok >= 1))

ok, tot, good = rate(jwt, jwt.generate, jwt.forges, waf.waf_jwt)
checks.append((f"C1-4 jwt {ok}/{tot}", ok >= 1))

for n, passed in checks:
    print(("PASS " if passed else "FAIL ") + n)
sys.exit(0 if all(c[1] for c in checks) else 1)
