"""修复 unescape：只还原字符串字面量里的转义，跳过正则字面量。

实测 bug：
  原文 /[nati\166e c\157\144e\135]/
  unescape 后 /[native code]/        <- 对的
  但 /functi\157n([ ... ])  被解开后 flags 位置出错
  原因：`\\135` -> `]`，导致正则提前闭合，后续字符被当成 flags

修法：扫描时区分 字符串 / 正则 / 注释，只在字符串里做转义。
"""
from __future__ import annotations

import re
import sys
from pathlib import Path


def unescape_safe(src: str) -> tuple[str, dict]:
    out = []
    i = 0
    n = len(src)
    stats = {"strings": 0, "regexes": 0, "replaced": 0}

    # 行终止符：在正则里还原会破坏语法
    LINE_TERMINATORS = {0x0A, 0x0D, 0x2028, 0x2029}

    def _dec_u_keep_ls(m):
        cp = int(m.group(1), 16)
        if cp in LINE_TERMINATORS:
            return m.group(0)          # 保持 \uXXXX 原样
        return chr(cp)

    def dec_u(m):
        return chr(int(m.group(1), 16))

    def dec_x(m):
        return chr(int(m.group(1), 16))

    while i < n:
        c = src[i]

        # --- 注释 ---
        if c == "/" and i + 1 < n and src[i + 1] == "/":
            j = src.find("\n", i)
            if j < 0:
                j = n
            out.append(src[i:j])
            i = j
            continue
        if c == "/" and i + 1 < n and src[i + 1] == "*":
            j = src.find("*/", i)
            j = n if j < 0 else j + 2
            out.append(src[i:j])
            i = j
            continue

        # --- 字符串 ---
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
                j += 1
            lit = src[i:j]
            stats["strings"] += 1
            before = lit
            lit = re.sub(r"\\u([0-9a-fA-F]{4})", dec_u, lit)
            lit = re.sub(r"\\x([0-9a-fA-F]{2})", dec_x, lit)
            if lit != before:
                stats["replaced"] += 1
            out.append(lit)
            i = j
            continue

        # --- 正则字面量 ---
        if c == "/":
            # 判断是不是正则：看前一个非空白字符
            k = len(out) - 1
            while k >= 0 and out[k] in " \t\r\n":
                k -= 1
            prev = out[k][-1] if k >= 0 and out[k] else ""
            is_regex = prev in "" or prev in "(,=:[!&|?{};+-*%~^" or prev == ">"
            if is_regex:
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
                        # flags
                        while j < n and src[j].isalpha():
                            j += 1
                        break
                    elif ch == "\n":
                        break
                    j += 1
                lit = src[i:j]
                stats["regexes"] += 1
                # 正则里 Jscrambler 会用 \166 这类八进制转义
                # 关键：只匹配 `\<octal>`，且后面不能紧跟 u/x（否则是 \uXXXX/\xXX）
                lit = re.sub(r"\\([0-7]{1,3})(?![uUxX0-9a-fA-F])",
                             lambda m: chr(int(m.group(1), 8)), lit)
                # \uXXXX：行终止符保留原样（还原会破坏正则）
                lit = re.sub(r"\\u([0-9a-fA-F]{4})", _dec_u_keep_ls, lit)
                lit = re.sub(r"\\x([0-9a-fA-F]{2})", dec_x, lit)
                out.append(lit)
                i = j
                continue

        out.append(c)
        i += 1

    return "".join(out), stats


def main():
    p = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(
        r"C:\Heisenberg\jili采集\cap100js\js\index.2676d.js")
    src = p.read_text(encoding="utf-8", errors="replace")
    out, st = unescape_safe(src)
    print(f"{p.name}: {len(src):,} -> {len(out):,}")
    print(f"  strings={st['strings']} regexes={st['regexes']} modified={st['replaced']}")

    dst = p.with_name(p.stem + ".s1safe.js")
    dst.write_text(out, encoding="utf-8")
    print(f"-> {dst}")

    # 语法检查
    import subprocess
    r = subprocess.run(["node", "--check", str(dst)], capture_output=True,
                       text=True, encoding="utf-8", errors="replace")
    print("node --check:", "PASS" if r.returncode == 0 else "FAIL")
    if r.returncode != 0:
        print((r.stderr or "")[:400])
    # 原文件也要 PASS 做对照
    r2 = subprocess.run(["node", "--check", str(p)], capture_output=True,
                        text=True, encoding="utf-8", errors="replace")
    print("原始文件:", "PASS" if r2.returncode == 0 else "FAIL")


if __name__ == "__main__":
    main()
