"""T-14 第一步：分析变量使用模式，为"语义命名"建立规则。

思路（不猜业务名，只按**用法**命名）：
  - 右值来自 `.length` / 被 `for` 循环比较     -> len / i
  - 被 `[i]` 索引                               -> arr / list
  - 被 `new X()` 构造                           -> inst
  - 是函数/被调用                               -> fn
  - 反复 += 字符串                              -> str
  - 用来 `.push(` / `.join(`                    -> arr
"""
from __future__ import annotations

import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
ROOT = Path(r"C:\Heisenberg\破解流水线\re_out")
SRC = ROOT / "index.2676d.s3.js"

src = SRC.read_text(encoding="utf-8", errors="replace")
print(f"{SRC.name}  {len(src):,}")

# 收集所有变量声明
decls = set()
for m in re.finditer(r"\b(?:var|let|const)\s+([^;]{1,400}?)(?:;|\)\s*\{)", src):
    for part in m.group(1).split(","):
        name = re.match(r"\s*([A-Za-z_$][\w$]*)", part)
        if name:
            decls.add(name.group(1))
# 函数参数
for m in re.finditer(r"function\s*[\w$]*\s*\(([^)]{0,200})\)", src):
    for part in m.group(1).split(","):
        name = re.match(r"\s*([A-Za-z_$][\w$]*)", part)
        if name:
            decls.add(name.group(1))

print(f"变量总数 {len(decls)}")

# 每个变量的用法特征
feat = defaultdict(Counter)
for name in decls:
    n = re.escape(name)
    # 右值 = X.length
    if re.search(rf"=\s*{n}\.length\b", src):
        feat[name]["len_src"] += 1
    # X.length 被读
    if re.search(rf"\b{n}\.length", src):
        feat[name]["has_length"] += 1
    # X[i] 被索引
    if re.search(rf"\b{n}\[", src):
        feat[name]["indexed"] += 1
    # X.push
    if re.search(rf"\b{n}\.push\s*\(", src):
        feat[name]["push"] += 1
    # X.join
    if re.search(rf"\b{n}\.join\s*\(", src):
        feat[name]["join"] += 1
    # new X(
    if re.search(rf"new\s+{n}\s*\(", src):
        feat[name]["ctor"] += 1
    # X(...) 被调用
    if re.search(rf"\b{n}\s*\(", src):
        feat[name]["called"] += 1
    # X += "..." 或 X += Y
    if re.search(rf"\b{n}\s*\+=", src):
        feat[name]["plus_eq"] += 1
    # for(... X = 0 ...) 循环变量
    if re.search(rf"for\s*\(\s*(?:var\s+)?{n}\s*=", src):
        feat[name]["loopvar"] += 1
    # typeof X ===
    if re.search(rf"typeof\s+{n}\b", src):
        feat[name]["typeof"] += 1
    # X.call / X.apply
    if re.search(rf"\b{n}\.(?:call|apply)\s*\(", src):
        feat[name]["callable"] += 1
    # X.prototype
    if re.search(rf"\b{n}\.prototype", src):
        feat[name]["proto"] += 1

# 统计
print(f"\n有特征的变量 {len(feat)}")
print("\n=== 特征分布")
for f, c in Counter(k for v in feat.values() for k in v).most_common():
    print(f"  {f:12} {c}")

print("\n=== 样例（前 15 个有最多特征的变量）")
for name, f in sorted(feat.items(), key=lambda x: -sum(x[1].values()))[:15]:
    print(f"  {name:8} {dict(f)}")

# 看几个典型
print("\n=== 各类型样例")
for kind in ("len_src", "push", "join", "ctor", "plus_eq", "loopvar", "proto"):
    names = [n for n, f in feat.items() if kind in f][:5]
    print(f"  {kind:10} {names}")
