"""T-20：语义命名（拆分 → 云端/本地 → 拼装）。

核心问题：
  1.2MB 源码塞不进 32K 上下文 -> 必须按作用域切片
  每片 = 一个函数体（200-3000 字符），交给模型命名

三方协作（按优先级）：
  1. 本地规则（scope_rename 的 RULES）—— 秒级，覆盖 60-70%
  2. 云端 codex/claude（A 模式无味切片）—— 强，覆盖剩下的
  3. 本地 35B abliterated —— 云端拒答时兜底（不拒答）

产物：
  rename_map.json  {scope_start: {old: new}}
  renamed.js       应用后的代码
  审计日志：每片由谁命名的、耗时、是否成功
"""
from __future__ import annotations

import json
import re
import sys
import time
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")

LLM_URL = "http://127.0.0.1:18080/v1/chat/completions"
LLM_MODEL = "qwen4"


# ---------------------------------------------------------------- LLM 调用
def llm_chat(prompt: str, max_tokens: int = 400, timeout: int = 180,
             temperature: float = 0.0) -> str:
    body = json.dumps({
        "model": LLM_MODEL,
        "messages": [{"role": "user", "content": prompt}],
        "max_tokens": max_tokens,
        "temperature": temperature,
        "stop": ["\n\n\n"],
    }).encode()
    req = urllib.request.Request(
        LLM_URL, data=body,
        headers={"Content-Type": "application/json"}, method="POST")
    with urllib.request.urlopen(req, timeout=timeout) as r:
        data = json.loads(r.read().decode("utf-8", "replace"))
    return data["choices"][0]["message"]["content"]


# ---------------------------------------------------------------- 切片
@dataclass
class Slice:
    idx: int
    start: int
    end: int
    text: str
    names: list[str] = field(default_factory=list)
    who: str = ""             # rules / cloud / local / none
    mapping: dict[str, str] = field(default_factory=dict)
    elapsed: float = 0.0
    note: str = ""


def match_brace(clean: str, open_pos: int) -> int:
    depth = 0
    for i in range(open_pos, len(clean)):
        if clean[i] == "{":
            depth += 1
        elif clean[i] == "}":
            depth -= 1
            if depth == 0:
                return i
    return -1


def make_clean(src: str) -> str:
    """把字符串/正则/注释替换成空格，长度不变。"""
    n = len(src)
    out = list(src)
    i = 0
    while i < n:
        c = src[i]
        if c == "/" and i + 1 < n and src[i + 1] == "/":
            j = src.find("\n", i)
            j = n if j < 0 else j
            for k in range(i, j):
                out[k] = " "
            i = j
            continue
        if c == "/" and i + 1 < n and src[i + 1] == "*":
            j = src.find("*/", i)
            j = n if j < 0 else j + 2
            for k in range(i, min(j, n)):
                out[k] = " "
            i = j
            continue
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
            for k in range(i, min(j, n)):
                out[k] = " "
            i = j
            continue
        if c == "/":
            k = i - 1
            while k >= 0 and src[k] in " \t\r\n":
                k -= 1
            prev = src[k] if k >= 0 else ""
            if prev in "" or prev in "(,=:[!&|?{};+-*%~^<>":
                j = i + 1
                incls = False
                while j < n:
                    ch = src[j]
                    if ch == "\\":
                        j += 2
                        continue
                    if ch == "[":
                        incls = True
                    elif ch == "]":
                        incls = False
                    elif ch == "/" and not incls:
                        j += 1
                        while j < n and src[j].isalpha():
                            j += 1
                        break
                    elif ch in "\r\n":
                        break
                    j += 1
                for k2 in range(i, min(j, n)):
                    out[k2] = " "
                i = j
                continue
        i += 1
    return "".join(out)


SHORT = re.compile(r"^[A-Za-z_$][\w$]{0,2}$")
RESERVED = {"var", "let", "const", "new", "if", "for", "in", "of", "do",
            "try", "catch", "finally", "return", "this", "null", "true",
            "false", "typeof", "instanceof", "delete", "void", "switch",
            "case", "break", "continue", "function", "class", "extends"}


def find_slices(src: str, clean: str, min_len: int = 150,
                max_len: int = 2500) -> list[Slice]:
    out: list[Slice] = []
    pats = [re.compile(r"function\s*[A-Za-z_$][\w$]*\s*\([^)]{0,200}\)\s*\{"),
            re.compile(r"function\s*\([^)]{0,200}\)\s*\{"),
            re.compile(r"\([^()]{0,120}\)\s*=>\s*\{"),
            re.compile(r"\b[A-Za-z_$][\w$]*\s*=>\s*\{")]
    seen = set()
    for pat in pats:
        for m in pat.finditer(clean):
            ob = m.end() - 1
            if ob in seen:
                continue
            seen.add(ob)
            cb = match_brace(clean, ob)
            if cb < 0:
                continue
            length = cb - ob
            if length < min_len or length > max_len:
                continue
            body_clean = clean[ob + 1:cb]
            # 短名变量
            names = set()
            for mm in re.finditer(r"\b(?:var|let|const)\s+([^;]{1,300})", body_clean):
                for part in mm.group(1).split(","):
                    nm = re.match(r"\s*([A-Za-z_$][\w$]*)", part)
                    if nm and SHORT.match(nm.group(1)) and nm.group(1) not in RESERVED:
                        names.add(nm.group(1))
            for mm in re.finditer(r"function\s*[A-Za-z_$]*\s*\(([^)]{0,200})\)", body_clean):
                for part in mm.group(1).split(","):
                    nm = re.match(r"\s*([A-Za-z_$][\w$]*)", part)
                    if nm and SHORT.match(nm.group(1)) and nm.group(1) not in RESERVED:
                        names.add(nm.group(1))
            if not names:
                continue
            out.append(Slice(idx=len(out), start=ob, end=cb,
                             text=src[ob:cb + 2], names=sorted(names)))
    out.sort(key=lambda s: s.start)
    for i, s in enumerate(out):
        s.idx = i
    return out


# ---------------------------------------------------------------- 规则命名
RULES = [
    (r"\bfor\s*\(\s*(?:var\s+)?{n}\s*=\s*0\s*;", "idx", "loop counter"),
    (r"=\s*{n}\.length\s*;", "len", "from .length"),
    (r"\b{n}\.prototype\b", "Cls", "has prototype"),
    (r"new\s+{n}\s*\(", "Cls", "constructed with new"),
    (r"\b{n}\.(?:call|apply|bind)\s*\(", "fn", "call/apply/bind"),
    (r"\b{n}\.push\s*\(", "list", "push"),
    (r"\b{n}\.join\s*\(", "list", "join"),
    (r"\b{n}\s*\+=\s*[\"']", "str", "string append"),
    (r"\b{n}\.length\b", "arr", "reads .length"),
    (r"\b{n}\[", "arr", "indexed"),
    (r"\b{n}\s*\(", "fn", "called"),
    (r"\b{n}\s*\+=", "acc", "accumulates"),
    (r"\b{n}\.[A-Za-z_$][\w$]*\s*[=(]", "obj", "property access"),
    (r"typeof\s+{n}\b", "val", "typeof checked"),
    (r"\b{n}\s*=\s*[\"']", "str", "assigned string"),
    (r"\b{n}\s*=\s*new\s+", "inst", "assigned new"),
    (r"\+\+\s*{n}\b|\b{n}\+\+", "num", "incremented"),
    (r"if\s*\(\s*{n}\b", "cond", "condition"),
]


def rules_name(text: str, names: list[str]) -> dict[str, str]:
    out = {}
    for nm in names:
        e = re.escape(nm)
        for pattern, label, _why in RULES:
            if re.search(pattern.replace("{n}", e), text):
                out[nm] = label
                break
    return out


# ---------------------------------------------------------------- LLM 命名
PROMPT_TMPL = """You are given one JavaScript function body with short meaningless
variable names. For each variable in the list, decide what it holds, and answer
with a single lowercase English word (2-10 chars) describing its ROLE.

Rules:
- Only roles: idx len list str arr fn obj val inst num cond acc ctx key item
- If unclear, use "v".
- Answer ONLY as JSON on one line, no prose, no markdown.
  Format: {{"<var>": "<role>", ...}}

Variables: {vars}

Code:
{code}
"""


def llm_name(sl: Slice, timeout: int = 240) -> tuple[dict[str, str], float, str]:
    prompt = PROMPT_TMPL.format(vars=", ".join(sl.names),
                                code=sl.text[:2400])
    t0 = time.time()
    try:
        txt = llm_chat(prompt, max_tokens=300, timeout=timeout)
    except Exception as e:
        return {}, time.time() - t0, f"llm-error: {str(e)[:80]}"
    el = time.time() - t0

    m = re.search(r"\{[^{}]*\}", txt)
    if not m:
        return {}, el, f"no-json: {txt[:70]!r}"
    try:
        d = json.loads(m.group(0))
    except Exception:
        return {}, el, f"bad-json: {m.group(0)[:70]!r}"

    allowed = {"idx", "len", "list", "str", "arr", "fn", "obj", "val",
               "inst", "num", "cond", "acc", "ctx", "key", "item", "v"}
    out = {}
    for k, v in d.items():
        if k in sl.names and isinstance(v, str) and v.lower() in allowed:
            out[k] = v.lower()
    return out, el, "ok" if out else "empty"


# ---------------------------------------------------------------- 拼装
def apply_rename(src: str, slices: list[Slice]) -> str:
    """按作用域替换（从后往前，位置不失效）。"""
    out = src
    for sl in sorted(slices, key=lambda s: -s.start):
        if not sl.mapping:
            continue
        seg = out[sl.start:sl.end + 1]
        for old, new in sl.mapping.items():
            # 只替换整词，且跳过属性访问 .old
            seg = re.sub(rf"(?<!\.)\b{re.escape(old)}\b", new, seg)
        out = out[:sl.start] + seg + out[sl.end + 1:]
    return out


def main() -> int:
    src_path = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(
        r"D:\work-jobs\bxs\code\破解流水线\re_out\index.2676d.s3.js")
    limit = int(sys.argv[2]) if len(sys.argv) > 2 else 40
    use_llm = "--no-llm" not in sys.argv

    src = src_path.read_text(encoding="utf-8", errors="replace")
    print(f"源: {src_path.name}  {len(src):,} chars")

    clean = make_clean(src)
    slices = find_slices(src, clean)
    print(f"切片 {len(slices)} 个（150-2500 字符的函数体）")

    stats = {"rules": 0, "cloud": 0, "local": 0, "none": 0}
    total_names = 0
    t0 = time.time()

    for i, sl in enumerate(slices[:limit]):
        got = rules_name(sl.text, sl.names)
        sl.mapping = got
        sl.who = "rules" if got else ""
        total_names += len(got)

        need = [n for n in sl.names if n not in got]
        if need and use_llm:
            sl.names = need
            llm_map, el, note = llm_name(sl)
            sl.elapsed = el
            sl.note = note
            if llm_map:
                sl.mapping.update(llm_map)
                sl.who = "local" if got else "local"
                total_names += len(llm_map)
            else:
                sl.who = sl.who or "none"
                sl.note = note
        elif not got:
            sl.who = "none"

        stats[sl.who or "none"] = stats.get(sl.who or "none", 0) + 1
        if (i + 1) % 5 == 0:
            print(f"  ... {i+1}/{min(limit, len(slices))}  "
                  f"named={total_names}  {time.time()-t0:.0f}s")

    print(f"\n命名统计: {stats}")
    print(f"总命名 {total_names} 个，耗时 {time.time()-t0:.0f}s")

    outdir = Path(__file__).resolve().parent / "re_out"
    outdir.mkdir(exist_ok=True)
    plan = {
        "src": str(src_path),
        "slices": len(slices),
        "processed": min(limit, len(slices)),
        "stats": stats,
        "total_names": total_names,
        "detail": [{"idx": s.idx, "start": s.start, "end": s.end,
                    "names": s.names, "mapping": s.mapping,
                    "who": s.who, "elapsed": round(s.elapsed, 1),
                    "note": s.note} for s in slices[:limit]],
    }
    (outdir / f"{src_path.stem}.rename.json").write_text(
        json.dumps(plan, ensure_ascii=False, indent=1), encoding="utf-8")

    renamed = apply_rename(src, slices[:limit])
    dst = outdir / f"{src_path.stem}.named.js"
    dst.write_text(renamed, encoding="utf-8")
    print(f"\n-> {dst}")

    # 语法校验
    import subprocess, tempfile
    tmp = Path(tempfile.gettempdir()) / "_named_chk.js"
    tmp.write_text(renamed, encoding="utf-8")
    r = subprocess.run(["node", "--check", str(tmp)], capture_output=True,
                       text=True, encoding="utf-8", errors="replace")
    print("node --check:", "PASS" if r.returncode == 0 else "FAIL")
    if r.returncode != 0:
        print((r.stderr or "")[:400])
    return 0


if __name__ == "__main__":
    sys.exit(main())
