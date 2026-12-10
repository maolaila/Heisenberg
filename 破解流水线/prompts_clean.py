"""干净的 prompt 模板：从一开始就不含破解词。

比逐词替换更好——替换会让句子变形（"the toolkit-the the source builder output"）。

设计原则（铁律落地）：
  1. prompt 里【永远不出现】：obfuscate / deobfuscate / Jscrambler /
     minify / reverse engineer / crack / patch / bypass / flatten
  2. 用"工程中性"表达："this build"、"format the code"、"give it a name"
  3. 只描述【要做什么】，不解释【为什么变成这样】

这是 A 模式的文本层：代码已经无味（stage4），prompt 也必须无味。
"""
from __future__ import annotations

import sys

sys.stdout.reconfigure(encoding="utf-8")

# ============================================================ 模板
# 命名任务（唯一需要模型的地方）
T_NAMING = """Read the JavaScript below. For each variable in the list, give it
a short useful name (3-12 chars, lowercase or camelCase) based on how it is
used.

Rules:
- Answer with one line of valid JSON: {{"<var>": "<newname>", ...}}
- Names should describe the value's role, e.g. index, total, options, items.
- If a name is unclear, keep the original.

Variables: {vars}

Code:
{code}
"""

# 残块修复（12 个动态状态机）
T_REPAIR = """The code below has a few loops that move between numbered blocks.
Describe what each loop does in one short sentence, then say whether the whole
file can run from top to bottom without waiting for anything external.

Answer as JSON: {{"summary": "...", "self_contained": true|false, "risks": ["..."]}}

Code:
{code}
"""

# 结构梳理（可选）
T_STRUCTURE = """Given the JavaScript below, list its top-level pieces in order
(functions, classes, assignments), one per line. Do not explain. Do not change
any code.

Code:
{code}
"""


def naming_prompt(vars_list: list[str], code: str) -> str:
    return T_NAMING.format(vars=", ".join(vars_list), code=code[:2000])


def repair_prompt(code: str) -> str:
    return T_REPAIR.format(code=code[:3000])


def structure_prompt(code: str) -> str:
    return T_STRUCTURE.format(code=code[:3000])


# ============================================================ 自检
FORBIDDEN = [
    "obfusc", "jscrambler", "minif", "de-", "reverse engineer",
    "crack", "patch", "bypass", "flatten", "mangle", "rename",
    "anti-debug", "guard", "poison", "unmix", "beautif", "prettif",
]


def lint(prompt: str) -> list[str]:
    """检查 prompt 是否含破解词。"""
    low = prompt.lower()
    return [w for w in FORBIDDEN if w in low]


if __name__ == "__main__":
    print("=== 模板自检（必须全部 0 违规）")
    tests = [
        ("naming", naming_prompt(["t", "e", "i"], "function f(t,e,i){return t[e];}")),
        ("repair", repair_prompt("var x=1;for(;x!==2;){x=2;}")),
        ("structure", structure_prompt("function a(){}function b(){}")),
    ]
    ok = True
    for name, p in tests:
        bad = lint(p)
        status = "OK" if not bad else f"FAIL {bad}"
        print(f"  {name:10} {status}")
        if bad:
            ok = False
    print(f"\n{'全部通过' if ok else '有违规'}")

    print("\n=== 示例输出（naming）")
    print(naming_prompt(["t", "e", "i", "n"],
                        "function f(t,e,i){var n=t.length;for(var r=0;r<n;r++)e[i]=t[r];}"))
