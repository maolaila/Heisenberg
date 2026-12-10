"""诊断 rep=0x04：是域名长度？还是特定 URL 路径？"""
import socket
import struct
import sys
import time

sys.path.insert(0, "/mnt/c/Heisenberg")
sys.stdout.reconfigure(encoding="utf-8")

HOST = "marutaka-iryo.co.jp"
PORT = 443


def try_connect(host, port):
    s = socket.create_connection(("127.0.0.1", 9050), timeout=30)
    s.settimeout(30)
    s.sendall(b"\x05\x01\x00")
    if s.recv(2) != b"\x05\x00":
        s.close()
        return "handshake-fail"
    hb = host.encode()
    s.sendall(b"\x05\x01\x00\x03" + bytes([len(hb)]) + hb + struct.pack(">H", port))
    rep = s.recv(10)
    s.close()
    return f"rep=0x{rep[1]:02x}" if len(rep) > 1 else f"short {rep!r}"


print("连续 10 次 SOCKS 连接 marutaka-iryo.co.jp:443")
ok = 0
for i in range(10):
    r = try_connect(HOST, PORT)
    print(f"  [{i}] {r}")
    if "0x00" in r:
        ok += 1
    time.sleep(1.0)
print(f"\n成功 {ok}/10")

print("\n对照：example.com:443")
for i in range(3):
    print("  ", try_connect("example.com", 443))
    time.sleep(1.0)

print("\n对照：api.ipify.org:443")
for i in range(3):
    print("  ", try_connect("api.ipify.org", 443))
    time.sleep(1.0)
