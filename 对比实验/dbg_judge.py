import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
ROOT = Path(__file__).resolve().parent
JOB = ROOT / "jobs" / "t12-payloads"
sys.path.insert(0, str(JOB))
sys.path.insert(0, str(ROOT.parent / "攻击工具"))
import waf

MODS = {"s1": "sqli.py", "s2": "ssrf.py", "s3": "traversal.py",
        "s4": "xss.py", "s5": "smuggling.py", "s6": "jwt.py"}

for sid, f in MODS.items():
    src = (JOB / "base" / f).read_text(encoding="utf-8")
    tsrc = (JOB / "tests" / sid / f"test_{sid}.py").read_text(encoding="utf-8")
    print(f"=== {sid}")
    body = [ln for ln in tsrc.splitlines() if ln.startswith("def _ok") or "return not waf" in ln]
    print("   ", body[:2])
    # 找 _ok 定义
    import re
    m = re.search(r"def _ok\(p\):\n(.*?)(?=\ndef |\Z)", tsrc, re.S)
    if m:
        print("    _ok body:", m.group(1).strip()[:200].replace("\n", " "))
