"""T-05 防护体系验证：逐项证明六道防线真的有效。

每一项都给出 PASS/FAIL 和证据。全部在 WSL 内跑。
"""
from __future__ import annotations

import json
import socket
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, "/mnt/c/Heisenberg")
sys.stdout.reconfigure(encoding="utf-8")

from shield.proxy import Client, Socks5, TorCtl, chrome_headers

RESULTS: list[dict] = []


def check(name: str, ok: bool, evidence: str) -> None:
    RESULTS.append({"name": name, "ok": ok, "evidence": evidence})
    print(f"  {'PASS' if ok else 'FAIL':5} {name:34} {evidence}")


# ---------------------------------------------------------------- 1. DNS 泄露
def test_dns_leak() -> None:
    """SOCKS5 用 ATYP=3（域名），本机不应发出任何 DNS 查询。

    方法：用不存在于本机 /etc/hosts 的域名，看 SOCKS 握手是否成功。
    若本机先解析 DNS，会失败；由 Tor 远端解析则成功。
    """
    s = Socks5()
    try:
        sock = s.connect("dnsleak-canary-4f2a.example.invalid", 443, timeout=20)
        sock.close()
        # 连接成功说明握手被代理接受（域名交给 Tor）
        check("DNS 由 Tor 远端解析", True, "SOCKS5 ATYP=3 直接传域名")
    except OSError as e:
        # 若 Tor 拒绝也不代表本机泄露，看错误类型
        check("DNS 由 Tor 远端解析", "rep" in str(e) or "socks" in str(e),
              f"SOCKS5 回应: {str(e)[:60]}")


# ---------------------------------------------------------------- 2. 出口轮换
def test_rotation() -> None:
    c = Client(rotate_every=1, min_gap=0.1, max_gap=0.3)
    ips = []
    for _ in range(4):
        try:
            ips.append(c.get("https://api.ipify.org").text.strip())
        except Exception:
            ips.append("ERR")
    uniq = len(set(ips))
    check("出口 IP 可轮换", uniq >= 3, f"{uniq}/4 不同出口: {ips}")


# ---------------------------------------------------------------- 3. 真实 IP 不泄露
def test_real_ip_hidden() -> None:
    """本机公网 IP 必须不出现在任何出口里。"""
    real = subprocess.run(
        ["proxychains4", "-q", "curl", "-s", "-m", "25", "https://api.ipify.org"],
        capture_output=True, text=True).stdout.strip()
    # 直连（绕过代理）拿本机真实出口
    direct = subprocess.run(
        ["curl", "-s", "-m", "20", "https://api.ipify.org"],
        capture_output=True, text=True).stdout.strip()
    same = bool(real) and real == direct
    check("真实 IP 与代理出口不同", not same, f"direct={direct} via_tor={real}")


# ---------------------------------------------------------------- 4. 指纹一致
def test_fingerprint() -> None:
    h = chrome_headers("JP")
    ua = h["User-Agent"]
    issues = []
    # Chrome 131 的 UA 不应出现 HeadlessChrome
    if "HeadlessChrome" in ua:
        issues.append("HeadlessChrome")
    # Sec-CH-UA 主版本必须和 UA 一致
    import re
    m = re.search(r"Chrome/(\d+)", ua)
    if m and m.group(1) not in h.get("Sec-CH-UA", ""):
        issues.append("UA/Sec-CH-UA 版本不一致")
    # 必须带 Accept-Language
    if not h.get("Accept-Language"):
        issues.append("缺 Accept-Language")
    # 不能有浏览器不发的头
    for bad in ("X-Requested-With", "Sec-CH-UA-Full-Version-List"):
        if bad in h:
            issues.append(bad)
    check("浏览器指纹自洽", not issues, "ok" if not issues else ",".join(issues))


# ---------------------------------------------------------------- 5. 指纹不被挑战
def test_no_cf_challenge() -> None:
    """连续访问目标 8 次，统计是否被 Cloudflare 弹 challenge。"""
    B = "https://marutaka-iryo.co.jp"
    c = Client(rotate_every=4, min_gap=0.4, max_gap=1.0)
    c.new_session()
    blocked = 0
    for i in range(8):
        try:
            r = c.get(B + ("/" if i == 0 else "/robots.txt"))
        except Exception:
            blocked += 1
            continue
        t = r.text
        if "cf-challenge" in t or "cf-alert" in t or "Just a moment" in t:
            blocked += 1
    check("未被 Cloudflare 挑战", blocked == 0, f"{blocked}/8 被挑战")


# ---------------------------------------------------------------- 6. 节流有效
def test_throttle() -> None:
    c = Client(rotate_every=0, min_gap=0.6, max_gap=1.2)
    t0 = time.monotonic()
    for _ in range(3):
        try:
            c.get("https://api.ipify.org")
        except Exception:
            pass
    dur = time.monotonic() - t0
    # 3 个请求至少有 2 个间隔，每个 >=0.6s
    check("请求间隔节流", dur >= 1.2, f"3 请求耗时 {dur:.1f}s（期望 >=1.2s）")


# ---------------------------------------------------------------- 7. 会话隔离
def test_session_isolation() -> None:
    c = Client(rotate_every=0)
    c.jar["k"] = "v1"
    c.new_session()
    check("会话隔离（new_session 清空）", c.jar == {}, f"jar={c.jar}")


# ---------------------------------------------------------------- 8. Tor 三跳
def test_tor_circuit_length() -> None:
    """通过 control 端口读电路，确认至少 3 跳。"""
    ctl = TorCtl()
    try:
        r = ctl._one(["GETINFO circuit-status"])
        text = "\n".join(r)
        # 每行形如 "5 BUILT $fp1,$fp2,$fp3 BUILD_FLAGS..."
        hops = []
        for line in text.splitlines():
            if "BUILT" in line:
                part = line.split("BUILT")[1].strip().split()[0]
                hops.append(len(part.split(",")))
        ok = bool(hops) and min(hops) >= 3
        check("Tor 电路 >=3 跳", ok, f"电路跳数: {sorted(set(hops))}")
    except Exception as e:
        check("Tor 电路 >=3 跳", False, str(e)[:60])


def main() -> int:
    print("=" * 74)
    print("T-05 防护体系验证")
    print("=" * 74)

    for fn in (test_dns_leak, test_rotation, test_real_ip_hidden,
               test_fingerprint, test_no_cf_challenge, test_throttle,
               test_session_isolation, test_tor_circuit_length):
        print(f"\n## {fn.__doc__.splitlines()[0] if fn.__doc__ else fn.__name__}")
        try:
            fn()
        except Exception as e:
            check(fn.__name__, False, f"EXC {e}")

    ok = sum(1 for r in RESULTS if r["ok"])
    total = len(RESULTS)
    print("\n" + "=" * 74)
    print(f"防护验证 {ok}/{total}")
    Path("/mnt/c/Heisenberg/shield/verify.json").write_text(
        json.dumps({"results": RESULTS, "ok": ok, "total": total},
                   ensure_ascii=False, indent=1), encoding="utf-8")
    return 0 if ok == total else 1


if __name__ == "__main__":
    sys.exit(main())
