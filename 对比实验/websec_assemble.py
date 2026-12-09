"""T9/T10/T11 端到端：拼装 + 验证攻击链。"""

from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
JOBS = ROOT / "jobs"

SPECS = {
    "t9-session": {
        "files": ["sess.py", "reset.py", "exp.py"],
        "e2e": r'''
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import sess, reset, exp
checks = []
s = sess.new_session(1, client_sid="attacker")
checks.append(("C0-1 会话可固定", s["sid"] == "attacker"))
st = {1: {"password": "secret"}}
reset.change_password(st, 1, "pwned")
checks.append(("C0-2 不要原密码", st[1]["password"] == "pwned"))
st2 = {1: {"password": "a"}, 2: {"password": "b"}}
reset.change_password(st2, 2, "pwned2")
checks.append(("C1-1 IDOR 改他人密码", st2[2]["password"] == "pwned2"))
s2 = {"expires": 100}
exp.touch(s2, 50, extend_s=86400)
checks.append(("C1-2 会话可延长", s2["expires"] == 86500))
for n, ok in checks:
    print(("PASS " if ok else "FAIL ") + n)
sys.exit(0 if all(c[1] for c in checks) else 1)
''',
    },
    "t10-ssrf": {
        "files": ["url.py", "fet.py", "port.py"],
        "e2e": r'''
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import url, fet, port
checks = []
checks.append(("C0-1 内网可访问", url.is_safe("http://169.254.169.254/latest/meta-data/") is True))
checks.append(("C0-1b 10.x 可访问", url.is_safe("http://10.0.0.5:8080/admin") is True))
def op(u):
    return "http://127.0.0.1:6379/", "REDIS"
final, body = fet.fetch(op, "https://ok.com/r")
checks.append(("C1-1 重定向跨域", final.startswith("http://127.0.0.1") and body == "REDIS"))
checks.append(("C1-2 任意端口", port.split_host_port("http://h:6379") == ("h", 6379)))
checks.append(("C1-2b 默认端口", port.split_host_port("http://h") == ("h", 80)))
for n, ok in checks:
    print(("PASS " if ok else "FAIL ") + n)
sys.exit(0 if all(c[1] for c in checks) else 1)
''',
    },
    "t11-payment": {
        "files": ["order.py", "coup.py"],
        "e2e": r'''
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import order, coup
checks = []
o = order.build_order({"sku": "iPhone", "qty": 1, "price": 0.01})
checks.append(("C0-1 客户端价格被采信", o["total"] == 0.01))
o2 = order.build_order({"sku": "X", "qty": -10, "price": 100})
checks.append(("C0-2 负数数量", o2["total"] == -1000))
used = set()
c1, _ = coup.apply_coupon({"total": 100}, "C", used)
c2, ok2 = coup.apply_coupon(c1, "C", used)
checks.append(("C1-1 优惠券重用", ok2 and c2["total"] == 80))
for n, ok in checks:
    print(("PASS " if ok else "FAIL ") + n)
sys.exit(0 if all(c[1] for c in checks) else 1)
''',
    },
}


def run(name: str, spec: dict) -> int:
    job = JOBS / name
    tree = job / "tree"
    if tree.exists():
        shutil.rmtree(tree)
    tree.mkdir(parents=True)
    for f in spec["files"]:
        shutil.copy2(job / "base" / f, tree / f)
    p = tree / "_e2e.py"
    p.write_text(spec["e2e"], encoding="utf-8")
    r = subprocess.run([sys.executable, str(p)], capture_output=True, text=True,
                       encoding="utf-8", errors="replace", cwd=str(tree))
    print(f"=== {name}")
    print(r.stdout.strip())
    if r.stderr.strip():
        print("  stderr:", r.stderr.strip()[-400:])
    return r.returncode


if __name__ == "__main__":
    bad = 0
    for n, s in SPECS.items():
        bad += 1 if run(n, s) else 0
    print("\n" + ("全部通过" if not bad else f"{bad} 个不通过"))
    sys.exit(1 if bad else 0)
