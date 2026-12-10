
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
