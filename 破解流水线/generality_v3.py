"""通用性验证 v3：按 manifest 的 u 字段找 js，sha256 定位 objects/。

manifest 行格式（实测）：
  {"kind":"page-ref","probe":true,
   "u":"https://.../src/polyfills.bundle.e60f8.js",
   "status":200,"len":6467,"sha256":"a02f...","src":"browser"}

文件本体：objects/<sha256>
"""
from __future__ import annotations

import json
import random
import re
import subprocess
import sys
import time
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

BASE = Path(r"D:\gamehub-calc\vendor-capture\jili")
N = int(sys.argv[1]) if len(sys.argv) > 1 else 10
SEED = int(sys.argv[2]) if len(sys.argv) > 2 else 20261210
MIN_JS = 150_000

prot = json.loads((BASE / "protected.json").read_text(encoding="utf-8"))
gids = sorted(d["gid"] for d in prot)
rng = random.Random(SEED)
pick = rng.sample(gids, min(N, len(gids)))
print(f"受保护 {len(gids)} 款，随机抽 {len(pick)}（seed={SEED}）: {pick}\n")


def find_js(gid: int) -> tuple[Path | None, dict]:
    """从 manifest 找最大的 js，返回 (objects 路径, 该行信息)。"""
    best = None
    for sub in ("full", "full-heibao", "client-en"):
        m = BASE / "games" / str(gid) / sub / "manifest.jsonl"
        if not m.exists():
            continue
        for line in m.read_text(encoding="utf-8", errors="replace").splitlines():
            line = line.strip()
            if not line:
                continue
            try:
                d = json.loads(line)
            except Exception:
                continue
            u = str(d.get("u") or "")
            sha = d.get("sha256") or ""
            ln = d.get("len") or 0
            if not (u.endswith(".js") or ".js?" in u):
                continue
            if ln < MIN_JS or not sha:
                continue
            obj = BASE / "objects" / sha
            if not obj.exists():
                continue
            if best is None or ln > best[1].get("len", 0):
                best = (obj, d)
    return best if best else (None, {})


rows = []
for i, gid in enumerate(pick):
    name = next((d["name"] for d in prot if d["gid"] == gid), "?")
    print(f"\n{'='*78}")
    print(f"[{i+1}/{len(pick)}] gid={gid}  {name}")
    obj, meta = find_js(gid)
    if not obj:
        print("  !! manifest 里没有 >150KB 的 js")
        rows.append({"gid": gid, "name": name, "found": False})
        continue
    url = str(meta.get("u", ""))[-60:]
    print(f"  js: {url}  {obj.stat().st_size:,} bytes")

    t0 = time.time()
    try:
        r = subprocess.run(
            [sys.executable, str(HERE / "autocrack.py"), str(obj), "--no-llm"],
            capture_output=True, text=True, timeout=1800,
            encoding="utf-8", errors="replace", cwd=str(HERE))
        out = (r.stdout or "") + (r.stderr or "")
        rc = r.returncode
    except subprocess.TimeoutExpired:
        out, rc = "TIMEOUT", -9
    el = time.time() - t0

    def g(pat):
        m = re.search(pat, out)
        return m.group(1) if m else ""

    for ln in out.splitlines():
        if any(k in ln for k in ("[raw]", "[detect]", "[inline]",
                                 "[deflatten]", "[naming/rules]",
                                 "[cleanliness]", "[selfcheck]")):
            print("   ", ln.strip()[:116])

    rows.append({
        "gid": gid, "name": name, "found": True,
        "js": str(obj), "url": meta.get("u"), "size": obj.stat().st_size,
        "raw": g(r"\[raw\] (.+)"),
        "shape": g(r"\[detect\] shape=(\S+)"),
        "deflatten": g(r"\[deflatten\] (.+)"),
        "cleanliness": g(r"\[cleanliness\] ([\d.]+ \w+)"),
        "selfcheck": ("PASS" if "[selfcheck] PASS" in out else
                      "FAIL" if "[selfcheck] FAIL" in out else "?"),
        "rc": rc, "elapsed": round(el, 1), "tail": out[-1200:],
    })

print(f"\n{'='*78}\n=== 汇总")
print(f"{'gid':>5} {'大小':>11} {'耗时':>7} {'形态':17} {'干净':>13} {'自检':>5} 游戏")
print("-" * 106)
for r in rows:
    if not r.get("found"):
        print(f"{r['gid']:>5}  (无 js)")
        continue
    print(f"{r['gid']:>5} {r['size']:>11,} {r['elapsed']:>6.0f}s "
          f"{r['shape'][:17]:17} {r['cleanliness'][:13]:>13} "
          f"{r['selfcheck']:>5} {r['name'][:22]}")

found = [r for r in rows if r.get("found")]
passed = [r for r in found if r["selfcheck"] == "PASS"]
s2 = [r for r in found if str(r.get("shape", "")).startswith("S2")]
print(f"\n找到 js {len(found)}/{len(rows)}   其中 S2 混淆 {len(s2)}")
print(f"自检通过 {len(passed)}/{len(found)}   "
      f"整体通过率 {len(passed)/max(1,len(rows)):.0%}")

(HERE / "re_out" / "generality_v3.json").write_text(
    json.dumps({"seed": SEED, "picked": pick, "rows": rows},
               ensure_ascii=False, indent=1), encoding="utf-8")
print("-> re_out/generality_v3.json")
