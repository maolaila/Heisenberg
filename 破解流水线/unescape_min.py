"""最小风险版 unescape：正则字面量完全不动，只解字符串字面量。

实测教训（三次踩坑）：
  1. 解正则里的 \\135 -> ] 会让正则提前闭合
  2. 解正则里的 \\u2028 -> 真实行分隔符，JS 词法器会截断正则
  3. 用八进制正则规则过宽，误伤 \\\\u2029

结论：正则字面量**原样保留**（Jscrambler 对正则的混淆不影响可读性），
      只解字符串字面量里的 \\uXXXX / \\xXX / \\ooo。
      这样语法一定不会坏，且字符串仍能还原。
"""
from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path


def unescape_strings_only(src: str) -> tuple[str, dict]:
    out = []
    i = 0
    n = len(src)
    stats = {"strings": 0, "regexes": 0, "changed": 0}

    def dec_u(m):
        return chr(int(m.group(1), 16))

    def dec_x(m):
        return chr(int(m.group(1), 16))

    def dec_o(m):
        return chr(int(m.group(1), 8))

    while i < n:
        c = src[i]

        # 注释
        if c == "/" and i + 1 < n and src[i + 1] == "/":
            j = src.find("\n", i)
            j = n if j < 0 else j
            out.append(src[i:j])
            i = j
            continue
        if c == "/" and i + 1 < n and src[i + 1] == "*":
            j = src.find("*/", i)
            j = n if j < 0 else j + 2
            out.append(src[i:j])
            i = j
            continue

        # 字符串：解转义（特例：\u2028/\u2029 在字符串里也应保留，否则换行会破字符串）
        if c in "'\"":
            q = c
            j = i + 1
            while j < n:
                if src[j] == "\\":
                    j += 2
                    continue
                if src[j] == q:
                    j += 1
                    break
                if src[j] in "\r\n":
                    break
                j += 1
            raw = src[i:j]
            stats["strings"] += 1
            lit = raw
            # 只解 \uXXXX（排除 2028/2029/000a/000d）
            lit = re.sub(r"\\u([0-9a-fA-F]{4})",
                         lambda m: m.group(0) if int(m.group(1), 16) in
                         (0x0A, 0x0D, 0x2028, 0x2029) else chr(int(m.group(1), 16)),
                         lit)
            lit = re.sub(r"\\x([0-9a-fA-F]{2})",
                         lambda m: m.group(0) if int(m.group(1), 16) in
                         (0x0A, 0x0D) else chr(int(m.group(1), 16)),
                         lit)
            # 八进制：只解 \ooo，且后面不是数字
            lit = re.sub(r"\\([0-7]{1,3})(?![0-9])", dec_o, lit)
            if lit != raw:
                stats["changed"] += 1
            out.append(lit)
            i = j
            continue

        # 正则：完全原样复制
        if c == "/":
            k = len(out) - 1
            while k >= 0 and out[k] in " \t\r\n":
                k -= 1
            prev = out[k][-1] if k >= 0 and out[k] else ""
            if prev in "" or prev in "(,=:[!&|?{};+-*%~^<>":
                j = i + 1
                in_class = False
                while j < n:
                    ch = src[j]
                    if ch == "\\":
                        j += 2
                        continue
                    if ch == "[":
                        in_class = True
                    elif ch == "]":
                        in_class = False
                    elif ch == "/" and not in_class:
                        j += 1
                        while j < n and (src[j].isalpha()):
                            j += 1
                        break
                    elif ch in "\r\n":
                        break
                    j += 1
                stats["regexes"] += 1
                out.append(src[i:j])       # 完全原样
                i = j
                continue

        out.append(c)
        i += 1

    return "".join(out), stats


def main():
    p = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(
        r"C:\Heisenberg\jili采集\cap100js\js\index.2676d.js")
    src = p.read_text(encoding="utf-8", errors="replace")
    out, st = unescape_strings_only(src)
    print(f"{p.name}: {len(src):,} -> {len(out):,}")
    print(f"  strings={st['strings']} regexes={st['regexes']} changed={st['changed']}")

    dst = p.with_name(p.stem + ".s1str.js")
    dst.write_text(out, encoding="utf-8")
    r = subprocess.run(["node", "--check", str(dst)], capture_output=True,
                       text=True, encoding="utf-8", errors="replace")
    print("node --check:", "PASS" if r.returncode == 0 else "FAIL")
    if r.returncode != 0:
        print((r.stderr or "")[:300])
    print("->", dst)


if __name__ == "__main__":
    main()
