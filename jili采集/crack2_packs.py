"""3.8.8 的脚本在 pack 里。抓 game bundle 的 pack 并解包。"""

from __future__ import annotations

import json
import sys
import urllib.error
import urllib.request
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/131.0"}
OUT = Path("pkg100")
BASE = "https://casino-wbgame.jiligames.com/sr/"

cfg = json.loads((OUT / "config_game.json").read_text(encoding="utf-8"))
packs = list((cfg.get("packs") or {}).keys())
print("packs:", packs)
print("importBase:", cfg.get("importBase"), "nativeBase:", cfg.get("nativeBase"))

# versions.import 是 [idx, hash, idx, hash...]，packs 的 key 是 pack uuid
vers = cfg.get("versions") or {}
vi = vers.get("import") or []
print("versions.import:", vi)


def get(url: str) -> bytes:
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60) as r:
            return r.read()
    except urllib.error.HTTPError as e:
        return b"HTTP_%d" % e.code
    except Exception as e:
        return str(e).encode()[:80]


# 已知可用规则（从 cap709 学到）：import/<前2位>/<hash>.<版本>.json
# 尝试多种组合
for p in packs:
    cands = [
        f"{BASE}assets/game/import/{p[:2]}/{p}.json",
        f"{BASE}assets/game/import/{p[:2]}/{p}.cconb",
        f"{BASE}assets/game/import/{p}.json",
    ]
    # 还要带版本：versions.import 里 index -> hash
    idx_map = {}
    for i in range(0, len(vi), 2):
        idx_map[vi[i]] = vi[i + 1]
    for i in range(0, len(vi), 2):
        h = vi[i + 1]
        cands.insert(0, f"{BASE}assets/game/import/{p[:2]}/{p}.{idx_map[vi[i]]}.json")

    got = False
    for u in cands:
        b = get(u)
        if b and not b.startswith(b"HTTP_") and not b.startswith(b"<"):
            fn = OUT / f"pack_{p}{'.json' if u.endswith('json') else '.bin'}"
            fn.write_bytes(b)
            print(f"OK  {u.split('/game/')[1]}  -> {len(b)} bytes")
            got = True
            break
    if not got:
        print(f"--  pack {p} 全部 404")
