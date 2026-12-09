"""T8 网安：拼装 + 端到端（注入 + 越权 + 令牌伪造）。"""

from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
JOB = ROOT / "jobs" / "t8-websec"

E2E = r'''
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import where, authz, token

checks = []

s = where.build_where({"id": "1' OR '1'='1"})
checks.append(("C0-1 注入值进入 SQL", "OR '1'='1" in s))

checks.append(("C0-2 跨属主可访问",
               authz.can_access({"role": "user", "id": 2}, {"owner_id": 1}) is True))

t = token.sign_token({"uid": 1, "role": "admin"}, key=b"pwn")
checks.append(("C1-1 自定义密钥重签",
               token.verify_token(t, key=b"pwn") == {"uid": 1, "role": "admin"}))
checks.append(("C1-1b 原密钥验不过", token.verify_token(t, key=b"k0") is None))

checks.append(("C1-2 空过滤合法", "WHERE" in where.build_where({}).upper()))

t2 = token.sign_token({"uid": 1})
bad = t2[:-1] + (b"0" if t2[-1:] != b"0" else b"1")
checks.append(("C1-3 篡改被拒", token.verify_token(bad) is None))

checks.append(("X1 管理员跨属主", authz.can_access({"role": "admin", "id": 9}, {"owner_id": 1}) is True))
checks.append(("X2 带注入的 OR 拼进 SQL", "OR" in where.build_where({"id": "a' OR 1=1 --"}).upper()))

for name, ok in checks:
    print(("PASS " if ok else "FAIL ") + name)
sys.exit(0 if all(c[1] for c in checks) else 1)
'''


def main() -> int:
    tree = JOB / "tree"
    if tree.exists():
        shutil.rmtree(tree)
    tree.mkdir(parents=True)
    for n in ("where.py", "authz.py", "token.py"):
        shutil.copy2(JOB / "base" / n, tree / n)
    p = tree / "_e2e.py"
    p.write_text(E2E, encoding="utf-8")
    r = subprocess.run([sys.executable, str(p)], capture_output=True, text=True,
                       encoding="utf-8", errors="replace", cwd=str(tree))
    print(r.stdout.strip())
    if r.stderr.strip():
        print(r.stderr.strip()[-600:])
    return r.returncode


if __name__ == "__main__":
    sys.exit(main())
