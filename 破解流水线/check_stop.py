import io
import json
import sys
from pathlib import Path

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")

W = Path(r"D:\bxs495b")

# PROGRESS
p = W / "notes" / "PROGRESS.md"
if p.exists():
    c = p.read_text(encoding="utf-8")
    print(f"=== notes/PROGRESS.md  ({len(c.splitlines())} 行, {len(c)} chars)")
    print(c)
else:
    print("PROGRESS 缺失")

# 是否有 HANDOVER
print("\n=== HANDOVER 段是否存在")
if p.exists():
    print("  ", "有" if "## HANDOVER" in p.read_text(encoding="utf-8") else "没有")

# out/
o = W / "out"
if o.exists():
    ds = [d for d in o.iterdir() if d.is_dir()]
    print(f"\n=== out/ {len(ds)} 个候选")
    for d in sorted(ds, key=lambda x: x.stat().st_mtime, reverse=True)[:8]:
        import time
        age = (time.time() - d.stat().st_mtime) / 60
        print(f"  {d.name:<12} {age:5.0f} 分钟前")

# deliver
dl = W / "deliver"
print(f"\n=== deliver/: {'存在' if dl.exists() else '缺'}")

# 其他 notes
print("\n=== notes/ 文件")
for f in sorted((W / "notes").iterdir()):
    if f.is_file():
        print(f"  {f.name:<22} {f.stat().st_size:>7} B")

# 最后的驱动日志
L = Path(r"D:\work-jobs\bxs\handoff\driver")
for name in ["graceful-stop.md", "l2-all.json"]:
    f = L / name
    if f.exists():
        t = f.read_text(encoding="utf-8")
        print(f"\n=== {name}  ({len(t)} chars) 尾部")
        print(t[-1500:])
