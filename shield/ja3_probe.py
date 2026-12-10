"""验证目标是否在检测 TLS/JA3 指纹。

方法：同一出口 IP 下，用两种 TLS 客户端访问，看响应是否不同。
  A. Python ssl（默认 ClientHello，cipher 顺序与 Chrome 不同）
  B. curl（也是 OpenSSL，但版本/cipher 顺序不同）

若两者都 200 且内容一致 -> 说明当前没按 JA3 拦（至少没拦我们）
"""
import ssl
import subprocess
import sys
sys.path.insert(0, "/mnt/c/Heisenberg")
sys.stdout.reconfigure(encoding="utf-8")

B = "https://marutaka-iryo.co.jp/"

print("=== A. Python ssl")
import socket
from shield.proxy import Socks5

s = Socks5()
sock = s.connect("marutaka-iryo.co.jp", 443, timeout=25)
ctx = ssl.create_default_context()
ctx.set_alpn_protocols(["http/1.1"])
ss = ctx.wrap_socket(sock, server_hostname="marutaka-iryo.co.jp")
print("  TLS:", ss.version(), "cipher:", ss.cipher())
print("  ALPN:", ss.selected_alpn_protocol())
ss.sendall(b"GET / HTTP/1.1\r\nHost: marutaka-iryo.co.jp\r\n"
           b"User-Agent: Mozilla/5.0 Chrome/131.0.0.0\r\n"
           b"Accept: text/html\r\nAccept-Encoding: identity\r\n"
           b"Connection: close\r\n\r\n")
data = b""
while True:
    chunk = ss.recv(65536)
    if not chunk:
        break
    data += chunk
head = data.split(b"\r\n\r\n")[0].decode("latin-1")
print("  status line:", head.splitlines()[0])
ss.close()

print("\n=== B. curl (SAME circuit)")
out = subprocess.run(
    ["proxychains4", "-q", "curl", "-s", "-o", "/dev/null", "-w",
     "http=%{http_code} tls=%{ssl_verify_result} time=%{time_total}",
     "-m", "30", "-A", "Mozilla/5.0 Chrome/131.0.0.0",
     "--tlsv1.2", B],
    capture_output=True, text=True)
print(" ", out.stdout.strip() or out.stderr.strip()[:120])

print("\n=== C. curl with TLS1.3 only")
out2 = subprocess.run(
    ["proxychains4", "-q", "curl", "-s", "-o", "/dev/null", "-w",
     "http=%{http_code} time=%{time_total}",
     "-m", "30", "--tlsv1.3", B],
    capture_output=True, text=True)
print(" ", out2.stdout.strip() or out2.stderr.strip()[:120])

print("\n=== D. 故意用老 TLS 1.0（看是否被拒）")
out3 = subprocess.run(
    ["proxychains4", "-q", "curl", "-s", "-o", "/dev/null", "-w", "http=%{http_code}",
     "-m", "30", "--tlsv1.0", "--tls-max", "1.0", B],
    capture_output=True, text=True)
print(" ", out3.stdout.strip() or out3.stderr.strip()[:120])
