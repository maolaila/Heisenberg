"""通用性验证 v5：按"游戏逻辑层"判据选文件，随机抽 20 款。

关键改进：
  - 用 pick_target 的评分选文件（排除引擎/运行时）
  - 支持"某款没有逻辑层 js"时跳过并记录
  - 统计：找到逻辑层 / 需要破解（S2）/ 破解通过

这一步是"通用"的最终验证：
  随机 20 款不同游戏，看能不能全部走通。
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
N = int(sys.argv[1]) if len(sys.argv) > 1 else 20
SEED = int(sys.argv[2]) if len(sys.argv) > 2 else 20261210
MIN_JS = 100_000

EXCLUDE_PAT = ["cocos-js/cc.", "/cc.", "polyfills", "system.bundle", "spine",
               "fflate", "import-map", "_virtual_cc", "wasm", "settings."]
PREFER_PAT = ["assets/game/", "assets/main/", "aeon-script",
              "chunks/bundle", "application."]


def url_score(url: str, size: int) -> int:
    u = url.lower()
    s = 0
    if any(p.lower() in u for p in EXCLUDE_PAT):
        s -= 10
    if any(p.lower() in u for p in PREFER_PAT):
        s += 10
    if 200_000 <= size <= 2_000_000:
        s += 3
    return s


def obj_path(sha: str) -> Path:
    return BASE / "objects" / sha[:2] / sha


prot = json.loads((BASE / "protected.json").read_text(encoding="utf-8"))
gids = sorted(d["gid"] for d in prot)
rng = random.Random(SEED)
pick = rng.sample(gids, min(N, len(gids)))
print(f"受保护 {len(gids)} 款，随机抽 {len(pick)}（seed={SEED}）")
print(f"{pick}\n")


def best_js(gid: int) -> tuple[Path | None, dict, int]:
    """按评分选最优 js。"""
    best: tuple[Path, dict, int] | None = None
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
            if ".js" not in u or ln < MIN_JS or not sha or len(sha) < 8:
                continue
            p = obj_path(sha)
            if not p.exists():
                continue
            sc = url_score(u, ln)
            if best is None or sc > best[2] or (sc == best[2] and ln > best[1].get("len", 0)):
                best = (p, d, sc)
    return best if best else (None, {}, 0)


rows = []
for i, gid in enumerate(pick):
    name = next((d["name"] for d in prot if d["gid"] == gid), "?")
    obj, meta, sc = best_js(gid)
    print(f"\n{'='*78}\n[{i+1}/{len(pick)}] gid={gid}  {name}  score={sc}")
    if not obj:
        print("  !! 无合适的 js")
        rows.append({"gid": gid, "name": name, "found": False, "score": sc})
        continue
    print(f"  {str(meta.get('u',''))[-58:]}")
    print(f"  {obj.stat().st_size:,} bytes")

    t0 = time.time()
    try:
        r = subprocess.run(
            [sys.executable, str(HERE / "autocrack.py"), str(obj), "--no-llm"],
            capture_output=True, text=True, timeout=2400,
            encoding="utf-8", errors="replace", cwd=str(HERE))
        out, rc = (r.stdout or "") + (r.stderr or ""), r.returncode
    except subprocess.TimeoutExpired:
        out, rc = "TIMEOUT", -9
    el = time.time() - t0

    def g(p):
        m = re.search(p, out)
        return m.group(1) if m else ""

    shape = g(r"\[detect\] shape=(\S+)")
    sc2 = g(r"\[cleanliness\] ([\d.]+ \w+)")
    verdict = ("PASS" if "[selfcheck] PASS" in out else
               "FAIL" if "[selfcheck] FAIL" in out else "SKIP")
    # S0 不算失败（本来就不需要破解）
    if shape == "S0_plain" and verdict != "PASS":
        verdict = "S0-OK"

    for ln in out.splitlines():
        if any(k in ln for k in ("[inline]", "[deflatten]",
                                 "[selfcheck]", "[cleanliness]")):
            print("   ", ln.strip()[:112])

    rows.append({
        "gid": gid, "name": name, "found": True, "score": sc,
        "js": str(obj), "url": meta.get("u"),
        "size": obj.stat().st_size, "shape": shape,
        "cleanliness": sc2, "verdict": verdict,
        "rc": rc, "elapsed": round(el, 1),
    })

print(f"\n{'='*78}\n=== 汇总")
print(f"{'gid':>5} {'sc':>3} {'大小':>11} {'耗时':>6} {'形态':16} {'结果':>7} 游戏")
print("-" * 104)
for r in rows:
    if not r.get("found"):
        print(f"{r['gid']:>5} {r.get('score',0):>3}  (无 js)")
        continue
    print(f"{r['gid']:>5} {r['score']:>3} {r['size']:>11,} "
          f"{r['elapsed']:>5.0f}s {str(r.get('shape',''))[:16]:16} "
          f"{r.get('verdict',''):>7} {r['name'][:22]}")

found = [r for r in rows if r.get("found")]
s2 = [r for r in found if str(r.get("shape", "")).startswith("S2")]
s2pass = [r for r in s2 if r.get("verdict") == "PASS"]
print(f"\n找到 js {len(found)}/{len(rows)}")
print(f"真混淆(S2) {len(s2)}   其中破解通过 {len(s2pass)}")
if s2:
    print(f"**S2 通过率 {len(s2pass)}/{len(s2)} = {len(s2pass)/len(s2):.0%}**")

(HERE / "re_out" / "generality_v5.json").write_text(
    json.dumps({"seed": SEED, "picked": pick, "rows": rows},
               ensure_ascii=False, indent=1), encoding="utf-8")
print("-> re_out/generality_v5.json")
