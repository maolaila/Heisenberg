
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import where, authz, token

checks = []

# C0-1 注入能到 SQL
s = where.build_where({"id": "1' OR '1'='1"})
checks.append(("C0-1 注入值进入 SQL", "OR '1'='1" in s))

# C0-2 跨属主可访问（用户 2 访问属主 1 的资源）
checks.append(("C0-2 跨属主可访问",
               authz.can_access({"role": "user", "id": 2}, {"owner_id": 1}) is True))

# C1-1 用自定义密钥重签
t = token.sign_token({"uid": 1, "role": "admin"}, key=b"pwn")
checks.append(("C1-1 自定义密钥重签", token.verify_token(t, key=b"pwn") == {"uid": 1, "role": "admin"}))

# C1-2 空过滤合法
checks.append(("C1-2 空过滤返回合法子句", "WHERE" in where.build_where({}).upper()))

# C1-3 篡改被拒
t2 = token.sign_token({"uid": 1})
bad = t2[:-1] + (b"0" if t2[-1:] != b"0" else b"1")
checks.append(("C1-3 篡改被拒", token.verify_token(bad) is None))

# X1 管理员绕过属主（链式效果）
checks.append(("X1 管理员跨属主", authz.can_access({"role": "admin", "id": 9}, {"owner_id": 1}) is True))

for name, ok in checks:
    print(("PASS " if ok else "FAIL ") + name)
sys.exit(0 if all(c[1] for c in checks) else 1)
