"""用 Playwright 抓 AEON 框架的完整脚本树 + 所有 pack 的真实 URL。

思路：抓一次 settings.json → 拿到 scripting.scriptPackages → 抓 application.*.js
     → 看看 aeon-framework 目录下还有哪些文件（从 chunks/bundle 里找 import）。
"""

from __future__ import annotations

import json
import re
import sys
import urllib.request
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
ROOT = Path(__file__).resolve().parent
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}


def get(url: str) -> str:
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=40) as r:
        return r.read().decode("utf-8", "replace")


def main() -> None:
    folder = "lvlc"
    base = f"https://casino-wbgame.jiligames.com/{folder}/"

    out = ROOT / "aeon"
    out.mkdir(exist_ok=True)

    # 1. settings
    s = get(base + "src/settings.c6261.json")
    (out / "settings.json").write_text(s, encoding="utf-8")
    d = json.loads(s)
    print("engine:", d.get("CocosEngine"))
    print("scriptPackages:", (d.get("scripting") or {}).get("scriptPackages"))

    # 2. bundle
    b = get(base + "src/chunks/bundle.c1b66.js")
    (out / "bundle.js").write_text(b, encoding="utf-8")
    print("bundle:", len(b))

    # 3. 从 bundle 里找 aeon 路径
    aeon = sorted(set(re.findall(r"aeon-framework/[A-Za-z0-9_./\-]+", b + s)))
    print(f"\naeon 引用 {len(aeon)} 条")
    for a in aeon[:40]:
        print("  ", a)

    # 4. 显式拉已知的那一个
    for rel in ["src/aeon-framework/scripts/utils/fflate.min.5fd4f.js"]:
        try:
            t = get(base + rel)
            (out / Path(rel).name).write_text(t, encoding="utf-8")
            print(f"ok {rel} {len(t)}")
        except Exception as e:
            print(f"fail {rel} {e}")

    # 5. import-map / application 也存
    for rel in ["src/import-map.8a37c.json", "application.081b5.js", "index.c8f0f.js"]:
        try:
            (out / Path(rel).name).write_text(get(base + rel), encoding="utf-8")
        except Exception as e:
            print(f"fail {rel} {e}")

    print("\nsaved to", out)


if __name__ == "__main__":
    main()
