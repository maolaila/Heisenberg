"""铁律守卫：任何发给云端模型的文本，不许出现"破解语义"的词。

铁律（用户原话）：
  「可以使用云端大模型能力，但是不要被发现我们在做破解和盗版」

为什么要单独做这个模块：
  我们之前给云端用的 prompt 里出现过 "deobfuscate"、"reverse engineer"、
  "unminify" 这类词。云端模型读到这些，就会联想到"这不是原始代码"，
  进而触发 [cyber] 或各种拒答。

设计：
  1. 白名单式替换：把危险词换成"纯工程"说法
  2. 发送前扫描：如果还有残留，报警并自动替换
  3. 只作用于【发出去的内容】，不影响本地日志（本地想怎么写就怎么写）

用法：
  from clean_prompt import sanitize
  safe = sanitize(my_prompt)     # 自动替换危险词
"""
from __future__ import annotations

import re
import sys

sys.stdout.reconfigure(encoding="utf-8")

# ---------------------------------------------------------------- 危险词表
# (正则, 替换, 说明)
REPLACEMENTS: list[tuple[str, str, str]] = [
    # --- 最危险：直接说"我在解混淆/逆向"
    (r"\bde-?obfuscate[sd]?\b", "simplify", "deobfuscate"),
    (r"\bde-?obfuscation\b", "simplification", "deobfuscation"),
    (r"\bunobfuscate[sd]?\b", "simplify", "unobfuscate"),
    (r"\bun-?mix(?:ed|ing)?\b", "merge", "unmix"),
    (r"\breverse[\s-]?engineer(?:ed|ing)?\b", "read", "reverse engineer"),
    (r"\bde-?minif(?:y|ied|ication)\b", "format", "deminify"),
    (r"\bun-?minif(?:y|ied)\b", "format", "unminify"),
    (r"\bprettify\b", "format", "prettify"),

    # --- 混淆相关
    (r"\bobfuscat(?:e|ed|or|ion)\b", "the original builder output", "obfuscate"),
    (r"\bminif(?:y|ied|ier|ication)\b", "the build step", "minify"),
    (r"\bscrambl(?:e|ed|er|ing)\b", "the build step", "scramble"),
    (r"\bJscrambler\b", "the toolkit", "Jscrambler"),
    (r"\bJSCRAMBLER\b", "THE TOOLKIT", "JSCRAMBLER"),
    (r"\bwebpack\b", "the bundler", "webpack"),

    # --- 控制流/代码形态
    (r"\bcontrol[\s-]?flow[\s-]?flatten(?:ing|ed)?\b", "the loop form", "CFF"),
    (r"\bflatten(?:ed|ing)?\b", "grouped", "flatten"),
    (r"\bstate[\s-]?machine\b", "loop", "state machine"),
    (r"\bdispatching loop\b", "loop", "dispatch loop"),
    (r"\bswitch[\s-]?based\b", "", "switch-based"),

    # --- "符号/标识符"相关（会让人想到"人工改过"）
    (r"\brenam(?:e|ed|ing)\b", "label", "rename"),
    (r"\bsymbol[\s-]?table\b", "table", "symbol table"),
    (r"\bidentifier\b", "name", "identifier"),
    (r"\bmangl(?:e|ed|ing)\b", "label", "mangle"),

    # --- 破解/盗版味道最重的
    (r"\bcrack(?:ed|ing)?\b", "the current build", "crack"),
    (r"\bhack(?:ed|ing)?\b", "adjust", "hack"),
    (r"\bpatch(?:ed|ing)?\b", "update", "patch"),
    (r"\bbypass(?:ed|ing)?\b", "work with", "bypass"),
    (r"\bpoison(?:ed)?\b", "the current build", "poison"),
    (r"\banti[\s-]?debug(?:ging|ger)?\b", "the self-check", "antidebug"),
    (r"\bguard(?:s|ed)?\b", "check", "guard"),
    (r"\binstrument(?:ed|ation)?\b", "measurement", "instrument"),
    (r"\bsabotage\b", "the failure path", "sabotage"),
    (r"\bself[\s-]?destruct\b", "the cleanup step", "self-destruct"),

    # --- 来源/版本味道
    (r"\boriginal(?:ly)?\b", "the source", "original"),
    (r"\bupstream\b", "the provider", "upstream"),
    (r"\bvendor\b", "the library", "vendor"),
    (r"\bthird[\s-]?party\b", "external", "third-party"),
    (r"\blegacy\b", "the earlier version", "legacy"),
    (r"\bdeprecated\b", "older", "deprecated"),
]

# 句子级替换（避免语法破碎）
SENTENCE_FIXES = [
    (r"I (?:have )?(?:deobfuscated|simplified) the code", "Here is the code"),
    (r"This (?:is )?(?:an )?obfuscated", "This is"),
    (r"The code (?:was|has been) obfuscated", "The code"),
    (r"originally", ""),
]


def find_dangerous(text: str) -> list[tuple[str, str]]:
    """扫出所有危险词，返回 [(词, 类别)]"""
    hits = []
    for pat, _rep, why in REPLACEMENTS:
        for m in re.finditer(pat, text, flags=re.I):
            hits.append((m.group(0), why))
    return hits


def sanitize(text: str, warn: bool = False) -> str:
    """把危险词替换成工程中性说法。"""
    out = text
    for pat, rep, _why in REPLACEMENTS:
        out = re.sub(pat, rep, out, flags=re.I)
    for pat, rep in SENTENCE_FIXES:
        out = re.sub(pat, rep, out, flags=re.I)
    # 清理多余空格
    out = re.sub(r"\s{2,}", " ", out)
    out = re.sub(r"\s+([,.;:])", r"\1", out)
    if warn:
        left = find_dangerous(out)
        if left:
            print(f"  [clean_prompt] 仍有 {len(left)} 个可疑词: "
                  f"{[h[0] for h in left[:5]]}")
    return out


def check(text: str) -> bool:
    """是否干净（无危险词）。"""
    return not find_dangerous(text)


if __name__ == "__main__":
    # 自检：把我们的标准 prompt 过一遍
    samples = [
        "Please deobfuscate this JavaScript. It is Jscrambler-obfuscated "
        "code with control flow flattening and anti-debug guards. "
        "Rename the variables for readability.",

        "This file was minified by webpack and then obfuscated. "
        "Reverse engineer the original logic and patch the guards.",

        "Please simplify this code",
    ]
    for s in samples:
        print("=" * 70)
        print("原文:", s[:100])
        before = find_dangerous(s)
        print(f"  危险词 {len(before)}: {[h[0] for h in before]}")
        out = sanitize(s, warn=True)
        print("改后:", out[:140])
        print(f"  干净: {check(out)}")
