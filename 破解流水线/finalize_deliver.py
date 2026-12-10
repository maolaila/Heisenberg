import json
import shutil
import sys
import time
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
DELIVER = Path(r"D:\work-jobs\bxs\deliver")
REF = DELIVER / "_reference"

# 把 gid0 挪到 _reference（它是我自己的测试样本，不是 JILI 游戏）
d = DELIVER / "0000_gid0"
if d.exists():
    REF.mkdir(parents=True, exist_ok=True)
    tgt = REF / "index.2676d_demo"
    if tgt.exists():
        shutil.rmtree(tgt)
    d.rename(tgt)
    print(f"0000_gid0 -> _reference/index.2676d_demo")
    # 修 README
    r = tgt / "README.md"
    if r.exists():
        t = r.read_text(encoding="utf-8")
        t = t.replace("# gid0（gid=0）",
                      "# index.2676d（参考样本，非 JILI 游戏）")
        r.write_text(t, encoding="utf-8")

# 重建 INDEX
items = []
for d2 in sorted(DELIVER.iterdir()):
    if not d2.is_dir() or d2.name == "_reference":
        continue
    m = d2 / "metrics.json"
    sha_f = d2 / "original.sha256"
    gid = int(d2.name.split("_")[0])
    name = d2.name.split("_", 1)[1].replace("_", " ") if "_" in d2.name else ""
    size = 0
    url = ""
    if sha_f.exists():
        t = sha_f.read_text(encoding="utf-8")
        for line in t.splitlines():
            if line.startswith("size: "):
                try:
                    size = int(line[6:])
                except ValueError:
                    pass
            if line.startswith("url: "):
                url = line[5:]
    cl = None
    if m.exists():
        try:
            j = json.loads(m.read_text(encoding="utf-8"))
            cl = (j.get("cleanliness") or {}).get("score")
        except Exception:
            pass
    items.append({"gid": gid, "name": name, "dir": d2.name,
                  "size": size, "cleanliness": cl, "url": url})

(DELIVER / "INDEX.json").write_text(json.dumps({
    "generated": time.strftime("%Y-%m-%d %H:%M:%S"),
    "count": len(items),
    "note": "每个子目录是一个游戏的破解产物，含 README.md 说明；"
            "_reference/ 是测试样本非游戏",
    "items": items,
}, ensure_ascii=False, indent=1), encoding="utf-8")

print(f"\n=== 最终交付包 {len(items)} 个游戏")
for it in items:
    print(f"  gid={it['gid']:<4} {it['name'][:30]:30} "
          f"{it['size']:>10,}B  clean={it['cleanliness']}")

# 计算总大小
total = sum(f.stat().st_size for f in DELIVER.rglob("*") if f.is_file())
print(f"\n交付包总大小: {total/1048576:.1f} MB")
