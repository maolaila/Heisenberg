#!/usr/bin/env python3
"""Tor 控制端口：cookie 认证 + NEWNYM 换电路 + 出口 IP 验证。

反追踪核心：每次探测前换一条独立出口，且验证出口确实变了。
"""
import socket
import subprocess
import sys
import time

CTL = ("127.0.0.1", 9051)
COOKIE = "/run/tor-bxs/control.authcookie"


def ctl(*cmds: str) -> list[str]:
    with open(COOKIE, "rb") as f:
        hexcookie = f.read().hex()
    out = []
    with socket.create_connection(CTL, timeout=8) as s:
        s.sendall(f"AUTHENTICATE {hexcookie}\r\n".encode())
        out.append(s.recv(256).decode(errors="replace").strip())
        for c in cmds:
            s.sendall(c.encode() + b"\r\n")
            out.append(s.recv(256).decode(errors="replace").strip())
        s.sendall(b"QUIT\r\n")
    return out


def exit_ip() -> str:
    p = subprocess.run(
        ["proxychains4", "-q", "curl", "-s", "-m", "35", "https://api.ipify.org"],
        capture_output=True, text=True)
    return (p.stdout or p.stderr).strip()


print("AUTH:", ctl()[0])
seen = []
for i in range(1, 5):
    r = ctl("SIGNAL NEWNYM")
    print(f"  newnym[{i}]:", r[0])
    time.sleep(8)          # 给 Tor 充分时间重建电路
    ip = exit_ip()
    print(f"  exit[{i}] = {ip}")
    seen.append(ip)

uniq = len(set(seen))
print(f"\n不同出口 {uniq}/{len(seen)}  ->  {'OK 可轮换' if uniq >= 3 else '轮换不足'}")
sys.exit(0 if uniq >= 3 else 1)
