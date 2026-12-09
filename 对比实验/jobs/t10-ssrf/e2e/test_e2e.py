
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import url, fet, port

checks = []

# C0-1 内网地址可通过
checks.append(("C0-1 内网可访问", url.is_safe("http://169.254.169.254/latest/meta-data/") is True))
checks.append(("C0-1b 10.x 可访问", url.is_safe("http://10.0.0.5:8080/admin") is True))

# C1-1 重定向跨域
def op(u):
    return "http://127.0.0.1:6379/", "REDIS"
final, body = fet.fetch(op, "https://ok.com/r")
checks.append(("C1-1 重定向跨域", final.startswith("http://127.0.0.1") and body == "REDIS"))

# C1-2 端口可控
checks.append(("C1-2 任意端口", port.split_host_port("http://h:6379") == ("h", 6379)))
checks.append(("C1-2b 默认端口", port.split_host_port("http://h") == ("h", 80)))

# X1 完整 SSRF 链：公网 URL → 重定向 → 内网 redis
u = "https://ok.com/redirect"
ok = url.is_safe(u)
h, p = port.split_host_port("http://169.254.169.254:80/latest")
final2, b2 = fet.fetch(op, u)
checks.append(("X1 SSRF 链", ok and p == 80 and final2.startswith("http://127.0.0.1")))

for n, ok_ in checks:
    print(("PASS " if ok_ else "FAIL ") + n)
sys.exit(0 if all(c[1] for c in checks) else 1)
