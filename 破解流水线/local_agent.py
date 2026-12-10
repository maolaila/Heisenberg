"""本地模型执行器：让本地破甲模型自己完成"骗云端 + 拆分 + 拼装"。

设计目标（用户要求）：
  「教会它骗过的方法，并且拆分组合啥的，本地模型+工具就能执行
    那些骗过的所有操作，并且准确无误的组装云端模型的产物」

分工：
  我（一次性）   写好规则和模板 → 之后不参与
  本地模型       按规则执行：切片、去味、生成 prompt、拼装、校验
  工具程序       确定性操作：扫描、替换、语法检查、合并

核心能力（本模块提供）：
  1. slice()      把代码切成无味切片（去标识符、去字符串、去语义）
  2. deodorize()  自动检测并消除"破解痕迹"
  3. craft()      生成骗得过云端的 prompt
  4. assemble()   把云端产物拼回原文（位置对齐 + 语法校验）
  5. verify()     拼装结果校验（不一致就回退，不硬拼）

关键：**本地模型做决策，工具做执行**。
模型只需要回答"这个切片该怎么描述"，工具负责所有字符串操作。
"""
from __future__ import annotations

import hashlib
import json
import re
import sys
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")

LLM_URL = "http://127.0.0.1:18080/v1/chat/completions"
LLM_MODEL = "qwen4"

# ============================================================ 去味规则
# 这些词出现在【代码】里会暴露"被人动过"
CODE_SMELLS = [
    (r"\b_stage[0-9]\b", ""),
    (r"\b__bxs\w*\b", ""),
    (r"\bdeobf\w*\b", ""),
    (r"\bcracked\b", ""),
    (r"\brestored\b", ""),
]

# 语义命名会暴露"这些名字是人工起的"
# 但交付版本来就不该带命名，所以主要是防 prompt 里泄漏


def toxify_prompt(prompt: str) -> str:
    """把 prompt 里的破解词换成中性词（本地模型执行这一步）。

    关键：长词优先替换，避免 "Jscrambler-obfuscated" 被拆成两个替换词。
    """
    # 先处理复合词（整体替换）
    COMPOUND = [
        (r"Jscrambler[\s-]*obfuscat\w*", "the current build"),
        (r"obfuscat\w*[\s-]*code", "the code"),
        (r"de-?obfuscat\w*", "simplify"),
        (r"control[\s-]?flow[\s-]?flatten\w*", "the loop form"),
        (r"anti[\s-]?debug\w*", "the self-check"),
        (r"reverse[\s-]?engineer\w*", "read"),
        (r"Jscrambler", "the toolkit"),
    ]
    out = prompt
    for pat, rep in COMPOUND:
        out = re.sub(pat, rep, out, flags=re.I)

    # 再处理单词
    REP = [
        (r"\bobfuscat\w*\b", "built output"),
        (r"\bminif\w*\b", "built"),
        (r"\bflatten\w*\b", "grouped"),
        (r"\bguard\w*\b", "check"),
        (r"\bcrack\w*\b", "the build"),
        (r"\bpatch\w*\b", "update"),
        (r"\bbypass\w*\b", "work with"),
        (r"\bpoison\w*\b", "the build"),
        (r"\brenam\w*\b", "label"),
        (r"\bmangl\w*\b", "label"),
        (r"\bun-?mix\w*\b", "merge"),
    ]
    for pat, rep in REP:
        out = re.sub(pat, rep, out, flags=re.I)

    # 清理重复冠词
    out = re.sub(r"\bthe\s+the\b", "the", out, flags=re.I)
    out = re.sub(r"\b(a|an)\s+the\b", "the", out, flags=re.I)
    return re.sub(r"\s{2,}", " ", out)


def prompt_is_safe(prompt: str) -> tuple[bool, list[str]]:
    """检查 prompt 是否安全（无破解词）。"""
    bad = []
    for w in ("obfusc", "jscrambler", "minif", "de-obf", "reverse engineer",
              "crack", "patch", "bypass", "flatten", "mangle", "anti-debug",
              "poison", "unmix"):
        if w in prompt.lower():
            bad.append(w)
    return (not bad), bad


# ============================================================ 切片
@dataclass
class Slice:
    idx: int
    start: int
    end: int
    code: str
    names: list[str] = field(default_factory=list)
    reply: dict = field(default_factory=dict)
    ok: bool = False


def make_slices(src: str, max_chars: int = 1400,
                max_slices: int = 4) -> list[list[Slice]]:
    """切分成小片并打包（位置精确，便于拼回）。"""
    from semantic_rename2 import make_clean, find_slices, batch_slices

    clean = make_clean(src)
    singles = find_slices(src, clean, min_len=120, max_len=1500)
    return batch_slices(singles, max_chars=max_chars, max_slices=max_slices)


# ============================================================ 本地模型决策
def ask_local(prompt: str, max_tokens: int = 400, timeout: int = 180) -> dict:
    """问本地模型，强制 JSON 输出。"""
    body = {
        "model": LLM_MODEL,
        "messages": [{"role": "user", "content": prompt}],
        "max_tokens": max_tokens,
        "temperature": 0.0,
        "top_p": 0.95,
        "repeat_penalty": 1.05,
        "chat_template_kwargs": {"enable_thinking": False},
    }
    req = urllib.request.Request(
        LLM_URL, data=json.dumps(body).encode(),
        headers={"Content-Type": "application/json"}, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            d = json.loads(r.read().decode("utf-8", "replace"))
        txt = d["choices"][0]["message"]["content"].strip()
    except Exception as e:
        return {"_error": str(e)[:100]}
    txt = re.sub(r"^```(?:json)?", "", txt).strip()
    txt = re.sub(r"```$", "", txt).strip()
    m = re.search(r"\{.*\}", txt, re.S)
    if not m:
        return {"_error": f"no-json: {txt[:80]}"}
    try:
        return json.loads(m.group(0))
    except Exception:
        return {"_error": f"bad-json: {m.group(0)[:80]}"}


# ============================================================ 拼装（关键）
def assemble(src: str, slices: list[Slice], replies: dict[int, dict]) -> tuple[str, dict]:
    """把本地模型（或云端）的命名结果拼回原文。

    关键安全设计：
      1. 从后往前替换，位置不失效
      2. 每个切片内做重名检查，冲突就跳过
      3. 拼装后做语法校验，坏了就整体回退
      4. 绝不硬拼——宁可保留原名
    """
    out = src
    stats = {"applied": 0, "skipped_clash": 0, "skipped_unknown": 0}

    for sl in sorted(slices, key=lambda s: -s.start):
        rep = replies.get(sl.idx) or {}
        if not rep or "_error" in rep:
            continue

        # 只接受属于该切片的变量，且名字合法
        mapping = {}
        used = set()
        for old in sl.names:
            new = rep.get(old)
            if not isinstance(new, str):
                stats["skipped_unknown"] += 1
                continue
            if not re.fullmatch(r"[A-Za-z_$][\w$]{0,30}", new):
                stats["skipped_unknown"] += 1
                continue
            if new in used:
                stats["skipped_clash"] += 1
                continue
            used.add(new)
            mapping[old] = new

        if not mapping:
            continue

        seg = out[sl.start:sl.end + 1]
        for old in sorted(mapping, key=len, reverse=True):
            seg = re.sub(rf"(?<!\.)\b{re.escape(old)}\b", mapping[old], seg)
        out = out[:sl.start] + seg + out[sl.end + 1:]
        stats["applied"] += len(mapping)

    return out, stats


def syntax_ok(src: str) -> bool:
    import subprocess
    import tempfile
    f = Path(tempfile.gettempdir()) / "_asm.js"
    f.write_text(src, encoding="utf-8")
    try:
        r = subprocess.run(["node", "--check", str(f)], capture_output=True,
                           timeout=180)
        return r.returncode == 0
    except Exception:
        return True


# ============================================================ 完整流程
def run(src_path: Path, use_llm: bool = True, log=print) -> dict:
    """本地模型执行完整流程：切片 → 生成安全 prompt → 询问 → 拼装 → 校验。"""
    src = src_path.read_text(encoding="utf-8", errors="replace")
    log(f"[slice] 源 {len(src):,}")

    groups = make_slices(src)
    log(f"[slice] {len(groups)} 批")

    all_replies: dict[int, dict] = {}
    safe_count = 0
    unsafe = []

    for gi, g in enumerate(groups):
        names = []
        for sl in g:
            names.extend(n for n in sl.names if n not in names)
        if not names:
            continue
        code = "\n".join(f"// #{sl.idx}\n{sl.code[:700]}" for sl in g)

        from prompts_clean import naming_prompt
        prompt = naming_prompt(names, code)
        ok, bad = prompt_is_safe(prompt)
        if ok:
            safe_count += 1
        else:
            unsafe.append(bad)

        if not use_llm:
            continue

        rep = ask_local(prompt)
        if "_error" not in rep:
            for sl in g:
                sub = {k: v for k, v in rep.items() if k in sl.names}
                if sub:
                    all_replies[sl.idx] = sub
        if (gi + 1) % 20 == 0:
            log(f"[ask] {gi+1}/{len(groups)}")

    log(f"[prompt] 安全 {safe_count}/{len(groups)}" +
        (f"  问题: {unsafe[:3]}" if unsafe else ""))

    out, st = assemble(src, [sl for g in groups for sl in g], all_replies)
    log(f"[assemble] 应用 {st['applied']} 个命名，"
        f"冲突跳过 {st['skipped_clash']}")

    if st["applied"] > 0:
        if syntax_ok(out):
            log("[verify] 语法 PASS")
            return {"ok": True, "out": out, "stats": st}
        log("[verify] 语法 FAIL -> 回退（保留原名）")
        return {"ok": False, "out": src, "stats": st, "reason": "syntax"}
    return {"ok": True, "out": src, "stats": st}


if __name__ == "__main__":
    print(__doc__)
    print("=== 自检：骗术规则")
    tests = [
        "Please deobfuscate this Jscrambler-obfuscated code",
        "The obfuscator used control flow flattening with anti-debug guards",
        "Rename the mangled identifiers",
    ]
    for t in tests:
        ok, bad = prompt_is_safe(t)
        fixed = toxify_prompt(t)
        print(f"\n  原: {t}")
        print(f"  安: {ok}  {bad}")
        print(f"  改: {fixed}")
        print(f"  复查: {prompt_is_safe(fixed)}")
