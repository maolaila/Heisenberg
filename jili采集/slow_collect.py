"""极慢速串行采集：每款间隔 5s，503 时退避 20s。

后台跑：python slow_collect.py
只采 settings.json（几百字节），拿到 engine 版本与脚本包名即可判定。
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
OUT = ROOT / "slots_probe.json"
LOG = ROOT / "collect.log"

UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/131.0"}


def fetch(url: str, timeout: int = 40) -> tuple[int, str, str]:
    req = urllib.request.Request(url, headers=UA)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            body = r.read().decode("utf-8", "replace")
            return r.status, body, (r.url if hasattr(r, "url") else "")
    except urllib.error.HTTPError as e:
        return e.code, "", ""
    except Exception as e:
        return -1, str(e)[:60], ""


def log(msg: str) -> None:
    line = f"{time.strftime('%H:%M:%S')} {msg}"
    print(line)
    with LOG.open("a", encoding="utf-8") as f:
        f.write(line + "\n")


def collect_one(gid: int, name: str) -> dict:
    out = {"gid": gid, "name": name}
    code, html, final = fetch(f"https://jiligames.com/PlusTrial/{gid}/en-US")
    if code != 200:
        out["err"] = f"trial {code}"
        return out
    m = re.search(r"https://casino-wbgame\.jiligames\.com/([A-Za-z0-9_\-]+)/", html)
    if not m:
        m = re.search(r"casino-wbgame\.jiligames\.com/([A-Za-z0-9_\-]+)/", final or "")
    if not m:
        out["err"] = "no folder"
        return out
    folder = m.group(1)
    out["folder"] = folder
    base = f"https://casino-wbgame.jiligames.com/{folder}/"

    # 1. 从 html 找入口 index.<hash>.js
    c2, entry_html, _ = fetch(base)
    if c2 != 200:
        out["err"] = f"base {c2}"
        return out
    m2 = re.search(r"System\.import\(['\"](\./index\.[0-9a-f]+\.js)['\"]\)", entry_html)
    settings_rel = None
    if m2:
        c3, entry_js, _ = fetch(base + m2.group(1).lstrip("./"))
        m3 = re.search(r'"(\./application\.[0-9a-f]+\.js)"', entry_js or "")
        if m3:
            c4, app_js, _ = fetch(base + m3.group(1).lstrip("./"))
            m4 = re.search(r"settingsPath:\s*['\"]([^'\"]+)['\"]", app_js or "")
            if m4:
                settings_rel = m4.group(1)

    # 2. 兜底：固定路径
    cands = [settings_rel] if settings_rel else []
    cands += ["src/settings.json", "settings.json"]
    for rel in cands:
        c5, s, _ = fetch(base + rel)
        if c5 == 200 and s.lstrip().startswith("{"):
            try:
                d = json.loads(s)
            except Exception:
                continue
            (CACHE / f"{gid}.json").write_text(s, encoding="utf-8")
            out["engine"] = d.get("CocosEngine")
            out["scripts"] = (d.get("scripting") or {}).get("scriptPackages")
            out["bundles"] = (d.get("assets") or {}).get("bundleVers")
            return out
        if c5 in (429, 503):
            out["err"] = f"settings {c5}"
            return out
    out["err"] = "no settings"
    return out


def main() -> None:
    games = json.loads((ROOT / "games.json").read_text(encoding="utf-8"))
    cats = games["categories"]
    todo = []
    for c in cats:
        if c["title"].lower().startswith("slot"):
            todo = c["games"]
    merged = {}
    if OUT.exists():
        merged = {r["gid"]: r for r in json.loads(OUT.read_text(encoding="utf-8"))}

    done = {g for g, r in merged.items() if r.get("engine")}
    log(f"start: total={len(todo)} already_ok={len(done)}")

    for i, g in enumerate(todo, 1):
        gid = g["gid"]
        if gid in done:
            continue
        r = collect_one(gid, g["name"])
        merged[gid] = r
        OUT.write_text(json.dumps(list(merged.values()), ensure_ascii=False, indent=1), encoding="utf-8")
        log(f"{i:3}/{len(todo)} {gid:5} {g['name'][:26]:26} {r.get('folder') or r.get('err')} {r.get('engine') or ''}")
        time.sleep(5 if not r.get("err") else 20)

    from collections import Counter
    eng = Counter((r.get("engine") or r.get("err")) for r in merged.values())
    log(f"done. distribution={eng.most_common()}")
    for r in merged.values():
        if r.get("engine") and "3.8.8" in str(r["engine"]):
            log(f"3.8.8 -> {r['gid']} {r['name']} {r.get('folder')}")


if __name__ == "__main__":
    main()
