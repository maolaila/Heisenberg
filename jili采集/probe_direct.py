"""直接构造 CDN URL，绕过 /PlusTrial 的 302（那一步最容易 503）。

已知：Chicken Dash JackPot → chickendash3
规律：名字小写去空格 + 可能带后缀数字。
做法：对每个候选 folder 试 src/settings.json（一次 200 字节左右）。
"""

from __future__ import annotations

import json
import re
import sys
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
ROOT = Path(__file__).resolve().parent
CACHE = ROOT / "cache"
CACHE.mkdir(exist_ok=True)
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/131.0"}


def head(url: str, timeout: int = 12) -> tuple[int, str]:
    req = urllib.request.Request(url, headers=UA)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, r.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        return e.code, ""
    except Exception:
        return -1, ""


def folders(name: str, gid: int) -> list[str]:
    base = re.sub(r"[^a-z0-9]", "", name.lower())
    cands = [base]
    for suf in ("3", "2", "1", "4", "5"):
        cands.append(base + suf)
    cands += [base + "x", base + "jackpot", base + "500", base + "deluxe"]
    return cands


def probe(gid: int, name: str) -> dict:
    for f in folders(name, gid):
        code, s = head(f"https://casino-wbgame.jiligames.com/{f}/src/settings.json")
        if code == 200 and s.strip().startswith("{"):
            try:
                d = json.loads(s)
            except Exception:
                continue
            (CACHE / f"{gid}.json").write_text(s, encoding="utf-8")
            return {"gid": gid, "name": name, "folder": f,
                    "engine": d.get("CocosEngine"),
                    "scripts": (d.get("scripting") or {}).get("scriptPackages")}
        time.sleep(0.25)
    return {"gid": gid, "name": name, "err": "not found"}


def main() -> None:
    games = json.loads((ROOT / "games.json").read_text(encoding="utf-8"))
    slots = next(c["games"] for c in games["categories"] if c["title"].lower().startswith("slot"))
    start = int(sys.argv[1]) if len(sys.argv) > 1 else 0
    end = int(sys.argv[2]) if len(sys.argv) > 2 else len(slots)
    todo = slots[start:end]
    print(f"探测 {start}..{end} / {len(slots)}")

    rows = []
    with ThreadPoolExecutor(max_workers=3) as ex:
        futs = [ex.submit(probe, g["gid"], g["name"]) for g in todo]
        for i, f in enumerate(futs, 1):
            r = f.result()
            rows.append(r)
            print(f"{i:3} {r['gid']:5} {r['name'][:30]:30} {r.get('folder') or r.get('err')}  {r.get('engine')}")

    out = ROOT / "slots_probe.json"
    old = json.loads(out.read_text(encoding="utf-8")) if out.exists() else []
    merged = {r["gid"]: r for r in old}
    for r in rows:
        merged[r["gid"]] = r
    out.write_text(json.dumps(list(merged.values()), ensure_ascii=False, indent=1), encoding="utf-8")

    from collections import Counter
    eng = Counter(r.get("engine") or r.get("err") for r in merged.values())
    print("\n版本/状态分布：", eng.most_common())
    for r in merged.values():
        if r.get("engine") and "3.8.8" in str(r["engine"]):
            print("  3.8.8 ->", r["gid"], r["name"], r["folder"])


if __name__ == "__main__":
    main()
