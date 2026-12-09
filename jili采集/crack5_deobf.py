"""Jscrambler 风格解混淆（第一步：字符串还原 + 结构分析）。

真实样本：pkg100 的 index.2676d.js（1.24 MB，Jscrambler 处理过）

手法（从样本看出来的）：
1. 字符串全部写成 '\\u006f\\u0062\\x6a...' 的转义形式
2. 控制流打散成 `var d9=7; for(;d9!==4;){switch(d9){case 7:...}}`
3. 属性名也是转义字符串：Object['\\x64\\x65\\u0066...']

本脚本做：
- 统计语法特征（证明是 Jscrambler）
- 把 '\\uXXXX' / '\\xXX' 还原成可读字符（不改语义）
- 提取"字符串常量池"（Jscrambler 常把字符串抽到数组）
- 粗定位"看起来像校验/授权"的片段
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
SRC = Path("cap100js/js/index.2676d.js")
OUT = Path("crack")


def unescape_js_strings(text: str) -> str:
    """把 JS 字符串里的 \\uXXXX / \\xXX 还原（只还原，不改结构）。"""

    def u(m):
        try:
            return chr(int(m.group(1), 16))
        except ValueError:
            return m.group(0)

    def x(m):
        try:
            return chr(int(m.group(1), 16))
        except ValueError:
            return m.group(0)

    text = re.sub(r"\\u([0-9a-fA-F]{4})", u, text)
    text = re.sub(r"\\x([0-9a-fA-F]{2})", x, text)
    return text


def main() -> None:
    OUT.mkdir(exist_ok=True)
    t = SRC.read_text(encoding="utf-8", errors="replace")
    print(f"源: {SRC}  {len(t):,} chars")

    # 1. 语法特征统计
    feats = {
        "unicode_escapes": len(re.findall(r"\\u[0-9a-fA-F]{4}", t)),
        "hex_escapes": len(re.findall(r"\\x[0-9a-fA-F]{2}", t)),
        "switch_case": len(re.findall(r"\bswitch\s*\(", t)),
        "case_labels": len(re.findall(r"\bcase\s+\d+\s*:", t)),
        "for_loops": len(re.findall(r"\bfor\s*\(", t)),
        "random_calls": len(re.findall(r"Math\.random", t)),
        "fromCharCode": len(re.findall(r"fromCharCode", t)),
        "atob": len(re.findall(r"\batob\b", t)),
        "bracket_props": len(re.findall(r"\['\\?[\"']?[A-Za-z]", t)),
        "single_char_vars": len(re.findall(r"\b[a-zA-Z_$]{1,2}\b=", t)),
    }
    print("\n=== 语法特征（Jscrambler 指纹）")
    for k, v in feats.items():
        print(f"  {k:20} {v:,}")

    # 2. 还原字符串
    plain = unescape_js_strings(t)
    (OUT / "deobf_escapes.js").write_text(plain, encoding="utf-8")
    print(f"\n还原转义 -> crack/deobf_escapes.js  {len(plain):,} chars")

    # 3. 抽字符串常量池
    # Jscrambler 常把字符串放一大数组，形如 ["a","b",...]，用下标取
    arrays = re.findall(r"\[(\s*'[^']{1,80}'\s*(?:,\s*'[^']{1,80}'\s*){20,})\]", plain)
    print(f"\n=== 疑似字符串数组: {len(arrays)} 个")
    for i, a in enumerate(arrays[:3]):
        items = re.findall(r"'([^']*)'", a)
        print(f"  [{i}] {len(items)} 项，前 15: {items[:15]}")

    # 4. 关键词定位（还原后）
    print("\n=== 关键词（还原后）")
    for w in ["license", "License", "version", "check", "host", "domain", "token",
              "sign", "valid", "expire", "Annin", "SuperRich"]:
        idxs = [m.start() for m in re.finditer(w, plain)]
        if idxs:
            print(f"  {w:10} {len(idxs):5}  首处 @{idxs[0]}")

    stats = {"len": len(t), "features": feats, "arrays": len(arrays)}
    (OUT / "stats.json").write_text(json.dumps(stats, ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
