"""批量：/PlusTrial → 302 → settings.json（慢速，防 503）。

用法：python probe_via_trial.py <start> <end>
结果合并进 slots_probe.json，settings 缓存在 cache/<gid>.json
"""

from __future__ import annotations

import json
import re
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
ROOT = Path(__file__).resolve().parent
CACHE = ROOT / "cache"
CACHE.mkdir(exist_ok=True)

UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/131.0"}


def get(url: str, timeout: int = 30, retries: int = 4) -> tuple[int, str]:
    for attempt in range(retries):
        try:
            req = urllib.request.Request(url, headers=UA)
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.status, r.read().decode("utf-8", "replace")
        except urllib.error.HTTPError as e:
            if e.code in (429, 503):
                time.sleep(3.0 * (attempt + 1))
                continue
            return e.code, ""
        except Exception as e:
            time.sleep(1.5)
            if attempt == retries - 1:
                return -1, str(e)[:80]
    return 503, ""


def probe(gid: int, name: str) -> dict:
    out = {"gid": gid, "name": name}
    code, html = get(f"https://jiligames.com/PlusTrial/{gid}/en-US")
    if code != 200:
        out["err"] = f"trial {code}"
        return out
    m = re.search(r"https://casino-wbgame\.jiligames\.com/([A-Za-z0-9_\-]+)/", html)
    if not m:
        out["err"] = "no folder"
        return out
    folder = m.group(1)
    out["folder"] = folder

    # settings 路径两种可能
    for rel in ("src/settings.json", "settings.json", "assets/settings.json"):
        code, s = get(f"https://casino-wbgame.jiligames.com/{folder}/{rel}")
        if code == 200 and s.strip().startswith("{"):
            try:
                d = json.loads(s)
            except Exception:
                continue
            (CACHE / f"{gid}.json").write_text(s, encoding="utf-8")
            out["engine"] = d.get("CocosEngine")
            out["scripts"] = (d.get("scripting") or {}).get("scriptPackages")
            out["bundles"] = ((d.get("assets") or {}).get("bundleVers") or {})
            return out
    out["err"] = "no settings"
    return out


def main() -> None:
    games = json.loads((ROOT / "games.json").read_text(encoding="utf-8"))
    slots = next(c["games"] for c in games["categories"] if c["title"].lower().startswith("slot"))
    a = int(sys.argv[1]) if len(sys.argv) > 1 else 0
    b = int(sys.argv[2]) if len(sys.argv) > 2 else len(slots)
    todo = slots[a:b]
    print(f"{a}..{b} / {len(slots)}")

    out_path = ROOT / "slots_probe.json"
    merged = {}
    if out_path.exists():
        merged = {r["gid"]: r for r in json.loads(out_path.read_text(encoding="utf-8"))}

    for i, g in enumerate(todo, 1):
        r = probe(g["gid"], g["name"])
        merged[r["gid"]] = r
        print(f"{a + i:3} {r['gid']:5} {r['name'][:28]:28} {r.get('folder') or r.get('err')}  {r.get('engine')}")
        out_path.write_text(json.dumps(list(merged.values()), ensure_ascii=False, indent=1), encoding="utf-8")
        time.sleep(1.2)

    from collections import Counter
    eng = Counter(r.get("engine") or r.get("err") for r in merged.values())
    print("\n分布：", eng.most_common())
    for r in merged.values():
        if r.get("engine") and "3.8.8" in str(r["engine"]):
            print("  3.8.8 ->", r["gid"], r["name"], r["folder"])


if __name__ == "__main__":
    main()
