"""按 GAMEHUB-STANDARD.md 第 2 节：盘点 495 整款所有 JS，并分类。

分类判据（来自标准）：
  jscrambler : 高熵（>=5.8）、没有 _0x 变量名、明文字符串几乎看不到
  plain-obf  : 普通 _0x 混淆
  clean      : 没有混淆（如 Cocos 引擎本体）

输出：manifest.json（第 9 节格式）
"""
from __future__ import annotations

import hashlib
import json
import math
import re
import sys
from collections import Counter
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")

BASE = Path(r"D:\gamehub-calc\vendor-capture\jili")
GID = 495
OUT = Path(r"D:\work-jobs\bxs\gamehub-deliver") / f"{GID:04d}_Boxing_King_Title_Match"
OUT.mkdir(parents=True, exist_ok=True)


def obj_path(sha: str) -> Path:
    return BASE / "objects" / sha[:2] / sha


def entropy(s: str) -> float:
    """字符分布熵（bits/char）。混淆代码通常 5.8+。"""
    if not s:
        return 0.0
    n = len(s)
    c = Counter(s)
    return -sum((v / n) * math.log2(v / n) for v in c.values())


def classify(src: str) -> dict:
    n = max(1, len(src))
    ent = entropy(src)
    # _0x 变量名
    underscore = len(re.findall(r"\b_0x[0-9a-f]+\b", src))
    # 明文标识符（驼峰/自然词）
    natural = len(re.findall(r"\b[a-z][a-z0-9]{2,}(?:[A-Z][a-z0-9]+)+\b", src))
    # Jscrambler 特征
    pool_decl = len(re.findall(r"=\s*\[arguments\]", src))
    pool_add = len(re.findall(r"([A-Za-z_$][\w$]{0,14})\[(\d+)\]\s*\+=\s*\1\[(\d+)\]", src))
    state_loop = len(re.findall(
        r"for\s*\(\s*;\s*[A-Za-z_$][\w$]*(?:\[\d+\])?\s*!==\s*\d+\s*;\s*\)", src))
    case_cnt = len(re.findall(r"\bcase\s+\d+\s*:", src))
    # 可见明文 API 名
    apis = ["getElementById", "addEventListener", "querySelector",
            "requestAnimationFrame", "localStorage", "XMLHttpRequest",
            "JSON.stringify", "Math.floor", "Array.isArray", "Object.keys",
            "prototype", "createElement", "console.log"]
    api_hits = sum(1 for a in apis if a in src)

    # 判定
    if ent >= 5.8 and underscore < n / 20000 and api_hits <= 3:
        cls = "jscrambler"
    elif underscore > 5:
        cls = "plain-obf"
    elif ent >= 5.0 and api_hits <= 4 and (pool_decl > 0 or pool_add > 20):
        cls = "jscrambler"
    else:
        cls = "clean"

    return {
        "class": cls,
        "entropy": round(ent, 2),
        "underscore_0x": underscore,
        "natural_ident": natural,
        "pool_decl": pool_decl,
        "pool_add": pool_add,
        "state_loops": state_loop,
        "cases": case_cnt,
        "api_hits": api_hits,
        "chars": len(src),
    }


# 收集 495 所有 js（三个站 + 所有 bundle）
entries: dict[str, dict] = {}

for sub in ("full", "full-heibao", "client-en"):
    m = BASE / "games" / str(GID) / sub / "manifest.jsonl"
    if not m.exists():
        continue
    print(f"读 {sub}/manifest.jsonl")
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
        if ".js" not in u or not sha or len(sha) < 8:
            continue
        p = obj_path(sha)
        if not p.exists():
            continue
        if sha in entries:
            continue
        try:
            src = p.read_text(encoding="utf-8", errors="replace")
        except Exception:
            continue
        info = classify(src)
        info.update({
            "sha256": sha,
            "url": u,
            "path_in_game": "",
            "size": ln,
            "site": sub,
            "obj": str(p),
        })
        entries[sha] = info

print(f"\n找到 {len(entries)} 个 js\n")

# 按分类汇总
by_cls = Counter(e["class"] for e in entries.values())
print("=== 分类统计")
for k, v in by_cls.most_common():
    print(f"  {k:12} {v}")

print(f"\n=== jscrambler 文件（必须全部处理）")
js_files = [e for e in entries.values() if e["class"] == "jscrambler"]
js_files.sort(key=lambda e: -e["chars"])
for e in js_files:
    print(f"  {e['chars']:>10,}  ent={e['entropy']:>5}  "
          f"pool={e['pool_decl']}  state={e['state_loops']:<4}  "
          f"{str(e['url'])[-64:]}")

print(f"\n=== clean 文件（不处理）")
cl = [e for e in entries.values() if e["class"] == "clean"]
for e in sorted(cl, key=lambda x: -x["chars"])[:10]:
    print(f"  {e['chars']:>10,}  {str(e['url'])[-60:]}")

# 输出 manifest（第 9 节格式）
manifest = []
for e in entries.values():
    manifest.append({
        "path": e["url"],
        "class": e["class"],
        "original_sha256": e["sha256"],
        "output_sha256": None,
        "action": "untouched",
        "residual": {
            "pool_calls": None,
            "state_loops": [],
            "antidebug": [],
            "env_lock": [],
            "self_destruct": [],
        },
        "outbound_removed": [],
        "_meta": {
            "chars": e["chars"],
            "entropy": e["entropy"],
            "site": e["site"],
            "obj": e["obj"],
        },
    })

(OUT / "manifest.draft.json").write_text(
    json.dumps({"gid": GID, "total": len(entries),
                "by_class": dict(by_cls), "files": manifest},
               ensure_ascii=False, indent=1), encoding="utf-8")

print(f"\n-> {OUT / 'manifest.draft.json'}")
print(f"\njscrambler 需处理: {len(js_files)} 个（合计 "
      f"{sum(e['chars'] for e in js_files):,} chars）")
