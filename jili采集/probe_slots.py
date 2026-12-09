"""批量探测：对全部 slot 款拿 settings.json，读 CocosEngine 版本与脚本特征。

不下载全部资源，只读 1 个 JSON（每款 1 次请求，很轻）。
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

UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/131.0 Safari/537.36"}


def get(url: str, timeout: int = 25, retries: int = 3) -> tuple[int, str]:
    req = urllib.request.Request(url, headers=UA)
    for attempt in range(retries):
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.status, r.read().decode("utf-8", "replace")
        except urllib.error.HTTPError as e:
            if e.code == 429:
                time.sleep(2.0 * (attempt + 1))
                continue
            return e.code, ""
        except Exception as e:
            time.sleep(1.0)
            if attempt == retries - 1:
                return -1, str(e)[:80]
    return 429, ""


def probe(gid: int, name: str) -> dict:
    """gid → 试玩入口 → index.html → settings.json"""
    out = {"gid": gid, "name": name}
    # 1. 拿 302 目标
    code, html = get(f"https://jiligames.com/PlusTrial/{gid}/en-US")
    if code != 200 or not html:
        out["err"] = f"trial {code}"
        return out
    m = re.search(r"https://casino-wbgame\.jiligames\.com/([a-z0-9_]+)/index\.html", html)
    if not m:
        m2 = re.search(r"https://[^\"'\s]+/([a-z0-9_]+)/index\.html", html)
        out["err"] = "no index" if not m2 else ""
        if not m2:
            return out
        m = m2
    folder = m.group(1)
    out["folder"] = folder
    out["url"] = m.group(0)

    # 2. settings
    code, s = get(f"https://casino-wbgame.jiligames.com/{folder}/src/settings.json")
    if code != 200:
        # 有些款路径不同，从 index.html 里抠
        m2 = re.search(r"settingsPath:\s*['\"]([^'\"]+)['\"]", html)
        if m2:
            code, s = get(f"https://casino-wbgame.jiligames.com/{folder}/{m2.group(1)}")
    if code != 200:
        out["err"] = "no settings"
        return out
    try:
        d = json.loads(s)
    except Exception:
        out["err"] = "bad settings"
        return out
    out["engine"] = d.get("CocosEngine")
    sp = (d.get("scripting") or {}).get("scriptPackages") or []
    out["scripts"] = sp
    (CACHE / f"{gid}.json").write_text(s, encoding="utf-8")
    return out


def main() -> None:
    games = json.loads((ROOT / "games.json").read_text(encoding="utf-8"))
    slots = []
    for c in games["categories"]:
        if c["title"].lower().startswith("slot"):
            slots = c["games"]
            break
    slots = slots[:40]
    print(f"slot 款数：{len(slots)}（先取前 40 款试探，避免限流）")
    rows = []
    with ThreadPoolExecutor(max_workers=2) as ex:
        futs = [ex.submit(probe, g["gid"], g["name"]) for g in slots]
        for i, f in enumerate(futs, 1):
            r = f.result()
            rows.append(r)
            tag = r.get("engine") or r.get("err") or "?"
            print(f"{i:3}/{len(slots)}  {r['gid']:5} {r['name'][:32]:32} {tag}")
            time.sleep(0.8)
    (ROOT / "slots_probe.json").write_text(json.dumps(rows, ensure_ascii=False, indent=1), encoding="utf-8")

    from collections import Counter
    print("\n版本分布：", Counter(r.get("engine") for r in rows).most_common())
    e388 = [r for r in rows if r.get("engine") and "3.8.8" in str(r["engine"])]
    print(f"\n3.8.8 款：{len(e388)}")
    for r in e388:
        print("   ", r["gid"], r["name"], r.get("folder"), r.get("scripts"))


if __name__ == "__main__":
    main()
