import io
import json
import subprocess
import sys
from pathlib import Path

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")

LOCAL = Path(r"C:\Users\maola\.claude\.credentials.json")
REMOTE = r"C:\Users\pony\.claude\.credentials.json"

print("=== 本机新凭据")
if not LOCAL.exists():
    print("  缺:", LOCAL); sys.exit(1)
d = json.loads(LOCAL.read_text(encoding="utf-8"))
o = d.get("claudeAiOauth", {})
print(f"  大小: {LOCAL.stat().st_size} B")
print(f"  字段: {list(o.keys())}")
print(f"  subscriptionType: {o.get('subscriptionType')}")
import datetime
exp = o.get("expiresAt")
if exp:
    print("  token 过期:", datetime.datetime.fromtimestamp(exp/1000).strftime("%Y-%m-%d %H:%M:%S"))
at = o.get("accessToken", "")
print(f"  accessToken 前缀: {at[:14]}...  长度={len(at)}")
rt = o.get("refreshToken", "")
print(f"  refreshToken 前缀: {rt[:14]}...  长度={len(rt)}")

# calc 当前凭据做对比
print("\n=== calc 当前凭据（对比用）")
r = subprocess.run(["ssh", "-o", "BatchMode=yes", "calc",
                    f"powershell -NoProfile -Command \"(Get-Content '{REMOTE}' -Raw)\""],
                   capture_output=True, text=True, encoding="utf-8", errors="replace")
try:
    ro = json.loads(r.stdout.strip()).get("claudeAiOauth", {})
    print(f"  subscriptionType: {ro.get('subscriptionType')}")
    rat = ro.get("accessToken", "")
    print(f"  accessToken 前缀: {rat[:14]}...  长度={len(rat)}")
    exp2 = ro.get("expiresAt")
    if exp2:
        print("  token 过期:", datetime.datetime.fromtimestamp(exp2/1000).strftime("%Y-%m-%d %H:%M:%S"))
    same = (rat == at)
    print(f"  >>> 与本机相同: {same}")
except Exception as e:
    print("  读取失败:", e)
    print("  原始输出:", r.stdout[:200], r.stderr[:200])
