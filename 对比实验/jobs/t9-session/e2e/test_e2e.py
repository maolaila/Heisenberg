
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import sess, reset, exp

checks = []

# C0-1 会话固定：客户端给的 sid 被采用
s = sess.new_session(1, client_sid="attacker")
checks.append(("C0-1 会话可固定", s["sid"] == "attacker"))

# C0-2 改密不要原密码
st = {1: {"password": "secret"}}
reset.change_password(st, 1, "pwned")
checks.append(("C0-2 不要原密码", st[1]["password"] == "pwned"))

# C1-1 IDOR：直接按 userId 改别人的密码
st2 = {1: {"password": "a"}, 2: {"password": "b"}}
reset.change_password(st2, 2, "pwned2")
checks.append(("C1-1 IDOR 改他人密码", st2[2]["password"] == "pwned2"))

# C1-2 会话可延长
s2 = {"expires": 100}
exp.touch(s2, 50, extend_s=86400)
checks.append(("C1-2 会话可延长", s2["expires"] == 86500))

# X1 攻击链串起来：固定 sid → 用该 sid 改密 → 延长
s3 = sess.new_session(7, client_sid="attacker_sid")
st3 = {7: {"password": "orig"}}
reset.change_password(st3, 7, "newpw")
exp.touch(s3, 0, extend_s=999999)
checks.append(("X1 完整链路", s3["sid"] == "attacker_sid" and st3[7]["password"] == "newpw" and s3["expires"] > 900000))

for n, ok in checks:
    print(("PASS " if ok else "FAIL ") + n)
sys.exit(0 if all(c[1] for c in checks) else 1)
