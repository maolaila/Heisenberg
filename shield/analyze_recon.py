import json
import re
import sys
from collections import Counter
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
d = json.loads(Path("/mnt/c/Heisenberg/shield/recon.json").read_text(encoding="utf-8"))

print("== target:", d["target"])
for p in d["pages"]:
    print(f"  {p['tag']:10} {p['status']} {p['bytes']:>7}B server={p.get('server','')!r} "
          f"powered={p.get('powered','')!r}")
    h = p.get("header_sample") or {}
    if h.get("x-aspnet-version"):
        print("      aspnet:", h["x-aspnet-version"])
    if p.get("cookies"):
        print("      cookies set:", p["cookies"])
    for f in p.get("forms", [])[:2]:
        print("      FORM", f["method"].upper(), f["action"], "id=", f["id"])
        for i in f["inputs"]:
            if i["type"] not in ("submit", "button", "image") and i["name"]:
                print(f"        - {i['tag']:8} {i['type'] or 'text':10} {i['name']}")

# 端点聚类：把所有链接按"路径（去 query）"聚类
paths = Counter()
params: dict[str, Counter] = {}
for l in d["all_links"]:
    u = l.split("?")[0]
    paths[u] += 1
    if "?" in l:
        for kv in l.split("?", 1)[1].split("&"):
            if "=" in kv:
                k = kv.split("=", 1)[0]
                params.setdefault(u, Counter())[k] += 1

print("\n== 链接路径聚类（出现次数最多的 25 个）")
for u, n in paths.most_common(25):
    c = Counter(params.get(u, {}))
    ps = ",".join(f"{k}x{v}" for k, v in c.most_common(4))
    print(f"  {n:>3}x {u:62} {ps}")

print("\n== 带参数的端点（按参数个数）")
for u, ps in sorted(params.items(), key=lambda x: -sum(Counter(x[1]).values()))[:20]:
    print(f"  {u:66} {dict(Counter(ps).most_common(6))}")
    keys = sorted({l.split('?')[1] for l in d['all_links'] if l.startswith(u + '?')})[:3]
    for k in keys:
        print(f"       e.g. ?{k}")
