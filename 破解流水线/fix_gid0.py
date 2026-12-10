"""修 gid0：从 manifest 反查 hash -> gid/name。"""
from __future__ import annotations

import json
import re
import shutil
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
ROOT = Path(r"D:\work-jobs\bxs")
RUNS = ROOT / "runs"
DELIVER = ROOT / "deliver"
BASE = Path(r"D:\gamehub-calc\vendor-capture\jili")

# 建 hash -> (gid, name, url) 索引（扫所有 manifest）
print("扫 manifest 建索引...")
idx: dict[str, tuple[int, str, str]] = {}
prot = json.loads((BASE / "protected.json").read_text(encoding="utf-8"))
name_by_gid = {d["gid"]: d["name"] for d in prot}
gids = sorted(name_by_gid)

for gid in gids:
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
            sha = d.get("sha256") or ""
            u = str(d.get("u") or "")
            if sha and ".js" in u and sha not in idx:
                idx[sha] = (gid, name_by_gid.get(gid, f"gid{gid}"), u)
print(f"  索引 {len(idx)} 个 js")

# 处理 gid0 目录
fixed = 0
for d in list(DELIVER.iterdir()):
    if not d.is_dir() or not d.name.startswith("0000_"):
        continue
    sha_file = d / "original.sha256"
    if not sha_file.exists():
        continue
    txt = sha_file.read_text(encoding="utf-8")
    m = re.search(r"sha256: ([0-9a-f]+)", txt)
    if not m:
        continue
    sha = m.group(1)
    if sha not in idx:
        print(f"  !! {d.name}: sha {sha[:12]} 不在索引里")
        continue
    gid, name, url = idx[sha]
    safe = re.sub(r"[^\w\-]+", "_", name)[:40].strip("_")
    newdir = DELIVER / f"{gid:04d}_{safe}"
    if newdir.exists():
        # 合并：保留已有的，删掉重复
        print(f"  已存在 {newdir.name}，删除 {d.name}")
        shutil.rmtree(d)
    else:
        d.rename(newdir)
        print(f"  {d.name} -> {newdir.name}")
        # 更新 README 里的 gid/name
        readme = newdir / "README.md"
        if readme.exists():
            t = readme.read_text(encoding="utf-8")
            t = t.replace("# gid0（gid=0）", f"# {name}（gid={gid}）")
            t = re.sub(r"^# .*?（gid=0）$", f"# {name}（gid={gid}）",
                       t, count=1, flags=re.M)
            readme.write_text(t, encoding="utf-8")
        fixed += 1

print(f"\n修正 {fixed} 个")
print("\n=== 最终交付目录")
for d in sorted(DELIVER.iterdir()):
    if d.is_dir():
        has = [(x.name, x.stat().st_size) for x in d.iterdir() if x.is_file()]
        print(f"  {d.name:34} {len(has)} 文件")
