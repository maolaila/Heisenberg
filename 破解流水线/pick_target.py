"""选对文件：应该选"游戏逻辑层"而不是"引擎层"。

实测：
  引擎 cc.*.js   -> S0_plain（未混淆），破解无意义
  游戏逻辑层     -> S2_pool_flat（真混淆）

判据（按优先级）：
  1. 路径含 assets/game/ 或 assets/main/  -> 游戏逻辑
  2. 路径含 aeon-script/ 或 index.*.js     -> 可能是逻辑
  3. 排除 cocos-js/cc.*.js (引擎)
  4. 排除 polyfills/system/spine/fflate (运行时)
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")

EXCLUDE_PAT = [
    "cocos-js/cc.", "cc.", "polyfills", "system.bundle", "spine",
    "fflate", "import-map", "_virtual_cc", "wasm", "settings.",
]
PREFER_PAT = [
    "assets/game/", "assets/main/", "aeon-script", "chunks/bundle",
    "application.",
]


def score(url: str, size: int) -> int:
    u = url.lower()
    s = 0
    for p in EXCLUDE_PAT:
        if p.lower() in u:
            s -= 10
            break
    for p in PREFER_PAT:
        if p.lower() in u:
            s += 10
            break
    # 中等大小的更可能是逻辑（不是引擎也不是碎片）
    if 200_000 <= size <= 2_000_000:
        s += 3
    return s


def main() -> int:
    rows = json.loads(
        (Path(__file__).resolve().parent / "re_out" /
         "generality_v4.json").read_text(encoding="utf-8"))["rows"]
    print(f"{'gid':>5} {'score':>6} {'size':>11} {'shape':17} url")
    print("-" * 108)
    for r in rows:
        if not r.get("found"):
            continue
        sc = score(str(r.get("url")), r.get("size", 0))
        print(f"{r['gid']:>5} {sc:>6} {r.get('size',0):>11,} "
              f"{str(r.get('shape',''))[:17]:17} "
              f"...{str(r.get('url',''))[-56:]}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
