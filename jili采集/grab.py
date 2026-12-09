"""扫一个 gid 的完整包结构，并下载可分析的文件。

用法: python grab.py <gid> [outdir]
"""

from __future__ import annotations

import json
import re
import sys
import urllib.error
import urllib.request
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/131.0"}


def get(url: str, timeout: int = 40) -> tuple[int, bytes]:
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=timeout) as r:
            return r.status, r.read()
    except urllib.error.HTTPError as e:
        return e.code, b""
    except Exception as e:
        return -1, str(e).encode()[:100]


def text(url: str) -> str:
    code, b = get(url)
    return b.decode("utf-8", "replace") if code == 200 else ""


def main() -> None:
    gid = int(sys.argv[1])
    out = Path(sys.argv[2] if len(sys.argv) > 2 else f"pkg{gid}")
    out.mkdir(parents=True, exist_ok=True)

    # 1. 拿 folder：先看 302 Location，再从 HTML 找
    folder = None
    req = urllib.request.Request(f"https://jiligames.com/PlusTrial/{gid}/en-US", headers=UA)
    try:
        with urllib.request.urlopen(req, timeout=40) as r:
            final = r.url
            html = r.read().decode("utf-8", "replace")
        m = re.search(r"casino-wbgame\.jiligames\.com/([A-Za-z0-9_\-]+)/", final or "")
        if not m:
            m = re.search(r"casino-wbgame\.jiligames\.com/([A-Za-z0-9_\-]+)/", html)
        folder = m.group(1) if m else None
    except Exception as e:
        print("trial err:", e)
        return
    if not folder:
        print("no folder; html head:", html[:300])
        return
    print(f"gid={gid} folder={folder}")
    base = f"https://casino-wbgame.jiligames.com/{folder}/"
    (out / "trial_url.txt").write_text(final or "", encoding="utf-8")
    mu = re.search(r"https://casino-wbgame\.jiligames\.com/[^\"'\s]+", html)
    if mu:
        (out / "trial_url.txt").write_text(mu.group(0), encoding="utf-8")

    # 2. 基础文件
    files: dict[str, str] = {}
    idx = text(base)
    (out / "index.html").write_text(idx, encoding="utf-8")
    files["index.html"] = idx

    # 3. 从 index 找入口
    entry = re.search(r"System\.import\(['\"](\./index\.[0-9a-f]+\.js)['\"]\)", idx)
    ent = ""
    if entry:
        ent = text(base + entry.group(1).lstrip("./"))
        (out / "entry.js").write_text(ent, encoding="utf-8")

    # 4. application
    app_rel = re.search(r'"(\./application\.[0-9a-f]+\.js)"', ent or "")
    app = ""
    if app_rel:
        app = text(base + app_rel.group(1).lstrip("./"))
        (out / "application.js").write_text(app, encoding="utf-8")

    # 5. settings
    st = re.search(r"settingsPath:\s*['\"]([^'\"]+)['\"]", app or "")
    settings_rel = st.group(1) if st else "src/settings.json"
    s = text(base + settings_rel)
    (out / "settings.json").write_text(s, encoding="utf-8")
    if not s:
        print("  settings 空，可能是 B 类（无 settings）")
        return
    d = json.loads(s)
    print("  engine:", d.get("CocosEngine"))
    print("  scriptPackages:", (d.get("scripting") or {}).get("scriptPackages"))
    bv = (d.get("assets") or {}).get("bundleVers") or {}
    print("  bundles:", bv)

    # 6. 脚本包
    for sp in (d.get("scripting") or {}).get("scriptPackages") or []:
        rel = sp.replace("../", "")
        t = text(base + rel)
        if t:
            (out / "bundle.js").write_text(t, encoding="utf-8")
            print(f"  bundle: {len(t)} chars")

    # 7. 各 bundle config
    for name, ver in bv.items():
        c = text(f"{base}assets/{name}/config.{ver}.json")
        if c:
            (out / f"config_{name}.json").write_text(c, encoding="utf-8")
            try:
                cd = json.loads(c)
                print(f"  {name}: {len(cd.get('uuids') or [])} uuids, {len(cd.get('packs') or {})} packs")
            except Exception:
                pass

    # 8. import map + aeon
    im = re.search(r"import-map\.[0-9a-f]+\.json", idx)
    if im:
        mm = text(base + "src/" + im.group(0))
        (out / "import-map.json").write_text(mm, encoding="utf-8")
    aeon = text(base + "src/aeon-framework/scripts/utils/fflate.min.5fd4f.js")
    if aeon:
        (out / "aeon_fflate.js").write_text(aeon, encoding="utf-8")

    total = sum(f.stat().st_size for f in out.glob("*"))
    print(f"  saved {len(list(out.glob('*')))} files, {total} bytes -> {out}")


if __name__ == "__main__":
    main()
