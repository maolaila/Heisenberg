"""通用性验证 v2：从 119 款受保护游戏里随机抽 N 个不同游戏跑 autocrack。

为什么必须跨游戏：
  同一个包跑通只说明"能解这一个"。
  119 款是 119 个独立构建，跨过去才能证明通用性。

流程：
  1. 读 protected.json 拿 119 个 gid
  2. 随机抽 N 个（种子固定，可复现）
  3. 每个游戏：找它的 js 文件（objects/ 或 games/<gid>/full/）
  4. 跑 autocrack --no-llm
  5. 汇总通过率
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
PROT = BASE / "protected.json"
N = int(sys.argv[1]) if len(sys.argv) > 1 else 10
SEED = 20261210

prot = json.loads(PROT.read_text(encoding="utf-8"))
gids = sorted(d["gid"] for d in prot)
rng = random.Random(SEED)
pick = rng.sample(gids, min(N, len(gids)))
print(f"受保护游戏 {len(gids)} 款，随机抽 {len(pick)} 款（seed={SEED}）")
print(f"抽取: {pick}\n")


def find_js(gid: int) -> list[Path]:
    """找某游戏的主 js（优先 games/<gid>/full/，再退 objects/）。"""
    cands: list[Path] = []
    gdir = BASE / "games" / str(gid) / "full"
    if gdir.exists():
        cands = [p for p in gdir.rglob("*.js") if p.stat().st_size > 100_000]
        if cands:
            return sorted(cands, key=lambda p: -p.stat().st_size)
    # manifest 里找
    for gd in BASE.glob(f"games/{gid}/*"):
        m = gd / "manifest.jsonl"
        if m.exists():
            for line in m.read_text(encoding="utf-8", errors="replace").splitlines():
                if not line.strip():
                    continue
                try:
                    d = json.loads(line)
                except Exception:
                    continue
                sha = d.get("sha256") or d.get("hash")
                name = str(d.get("path") or d.get("url") or "")
                if sha and name.endswith(".js"):
                    obj = BASE / "objects" / sha
                    if obj.exists() and obj.stat().st_size > 100_000:
                        cands.append(obj)
    # 去重
    seen, out = set(), []
    for c in sorted(cands, key=lambda p: -p.stat().st_size):
        k = c.resolve()
        if k not in seen:
            seen.add(k)
            out.append(c)
    return out


rows = []
for i, gid in enumerate(pick):
    name = next((d["name"] for d in prot if d["gid"] == gid), "?")
    files = find_js(gid)
    print(f"\n{'='*78}")
    print(f"[{i+1}/{len(pick)}] gid={gid}  {name}")
    if not files:
        print("  !! 找不到 js")
        rows.append({"gid": gid, "name": name, "found": False})
        continue
    top = files[0]
    print(f"  js: {top.name}  {top.stat().st_size:,} bytes")
    if len(files) > 1:
        print(f"  (共 {len(files)} 个 >100KB，取最大)")

    t0 = time.time()
    try:
        r = subprocess.run(
            [sys.executable, str(HERE / "autocrack.py"), str(top), "--no-llm"],
            capture_output=True, text=True, timeout=1800,
            encoding="utf-8", errors="replace", cwd=str(HERE))
        out = (r.stdout or "") + (r.stderr or "")
        rc = r.returncode
    except subprocess.TimeoutExpired:
        out, rc = "TIMEOUT", -9
    el = time.time() - t0

    def grab(pat):
        m = re.search(pat, out)
        return m.group(1) if m else ""

    raw = grab(r"\[raw\] (.+)")
    det = grab(r"\[detect\] shape=(\S+)")
    dfl = grab(r"\[deflatten\] (.+)")
    cln = grab(r"\[cleanliness\] ([\d.]+) (\w+)")
    sc = "PASS" if "[selfcheck] PASS" in out else (
        "FAIL" if "[selfcheck] FAIL" in out else "?")

    for ln in out.splitlines():
        if any(k in ln for k in ("[raw]", "[detect]", "[inline]",
                                 "[deflatten]", "[naming/rules]",
                                 "[cleanliness]", "[selfcheck]")):
            print("   ", ln.strip()[:118])

    rows.append({
        "gid": gid, "name": name, "found": True, "js": str(top),
        "size": top.stat().st_size, "shape": det, "rc": rc,
        "elapsed": round(el, 1), "raw": raw, "deflatten": dfl,
        "cleanliness": cln, "selfcheck": sc,
    })

print(f"\n{'='*78}\n=== 汇总")
print(f"{'gid':>5} {'大小':>11} {'耗时':>7} {'形态':16} {'干净':>6} {'自检':>5}  游戏")
print("-" * 100)
for r in rows:
    if not r.get("found"):
        print(f"{r['gid']:>5}  (无 js)")
        continue
    print(f"{r['gid']:>5} {r['size']:>11,} {r['elapsed']:>6.0f}s "
          f"{r['shape'][:16]:16} {r['cleanliness'][:6]:>6} "
          f"{r['selfcheck']:>5}  {r['name'][:24]}")

found = [r for r in rows if r.get("found")]
passed = [r for r in found if r["selfcheck"] == "PASS"]
print(f"\n代码可解 {len(found)}/{len(rows)}   "
      f"自检通过 {len(passed)}/{len(found)}   "
      f"通过率 {len(passed)/max(1,len(rows)):.0%}")

(HERE / "re_out" / "generality_v2.json").write_text(
    json.dumps({"seed": SEED, "picked": pick, "rows": rows},
               ensure_ascii=False, indent=1), encoding="utf-8")
print("-> re_out/generality_v2.json")
