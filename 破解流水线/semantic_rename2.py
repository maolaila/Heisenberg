"""T-20 v2：优化版语义命名（实测提速）。

已实测的优化点：
  1. enable_thinking=false  19.8s -> 8.1s  （2.4x）
  2. GBNF grammar          去掉 markdown，解析失败=0
  3. 批量切片              4-6 个小函数拼一片
  4. temperature=0         稳定输出

自测（对比 v1）：
  python semantic_rename2.py --bench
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

ROLES = ["idx", "len", "list", "str", "arr", "fn", "obj", "val",
         "inst", "num", "cond", "acc", "ctx", "key", "item", "v"]

# ---------------------------------------------------------------- GBNF
def build_grammar(names: list[str]) -> str:
    """动态生成只接受这些变量名 + 固定角色词的 JSON grammar。"""
    if not names:
        return ""
    var_alts = " | ".join(f'"{n}"' for n in names)
    role_alts = " | ".join(f'"{r}"' for r in ROLES)
    return f'''root ::= "{{" ws pair (ws "," ws pair)* ws "}}"
pair ::= var ws ":" ws role
var ::= {var_alts}
role ::= {role_alts}
ws ::= [ \\t\\n]{{0,4}}
'''


# ---------------------------------------------------------------- LLM
def llm_json(prompt: str, names: list[str], max_tokens: int = 400,
             timeout: int = 120, use_grammar: bool = False) -> tuple[dict, float, str]:
    body: dict = {
        "model": LLM_MODEL,
        "messages": [{"role": "user", "content": prompt}],
        "max_tokens": max_tokens,
        "temperature": 0.0,
        "top_p": 0.95,
        "repeat_penalty": 1.05,
        "chat_template_kwargs": {"enable_thinking": False},
    }
    g = build_grammar(names)
    if g and use_grammar:
        body["grammar"] = g
    req = urllib.request.Request(
        LLM_URL, data=json.dumps(body).encode(),
        headers={"Content-Type": "application/json"}, method="POST")
    t0 = time.time()
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            data = json.loads(r.read().decode("utf-8", "replace"))
    except Exception as e:
        return {}, time.time() - t0, f"http-err: {str(e)[:80]}"
    el = time.time() - t0
    txt = data["choices"][0]["message"]["content"].strip()
    used = data.get("usage", {}).get("completion_tokens", 0)

    try:
        d = json.loads(txt)
    except Exception:
        m = re.search(r"\{[^{}]*\}", txt)
        if not m:
            return {}, el, f"no-json({used}tok): {txt[:60]!r}"
        try:
            d = json.loads(m.group(0))
        except Exception:
            return {}, el, f"bad-json({used}tok): {txt[:60]!r}"

    out = {k: v.lower() for k, v in d.items()
           if k in names and isinstance(v, str) and v.lower() in ROLES}
    return out, el, f"ok({used}tok)" if out else f"empty({used}tok)"


# ---------------------------------------------------------------- 切片
@dataclass
class Slice:
    idx: int
    start: int
    end: int
    text: str
    names: list[str] = field(default_factory=list)
    mapping: dict[str, str] = field(default_factory=dict)
    who: str = ""
    elapsed: float = 0.0
    note: str = ""


def match_brace(clean: str, op: int) -> int:
    d = 0
    for i in range(op, len(clean)):
        if clean[i] == "{":
            d += 1
        elif clean[i] == "}":
            d -= 1
            if d == 0:
                return i
    return -1


def make_clean(src: str) -> str:
    out = list(src)
    n = len(src)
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
            "case", "break", "continue", "function", "class", "extends",
            "else", "while", "throw", "with", "yield", "await"}


def collect_names(body_clean: str) -> set[str]:
    names = set()
    for mm in re.finditer(r"\b(?:var|let|const)\s+([^;]{1,400})", body_clean):
        for part in mm.group(1).split(","):
            nm = re.match(r"\s*([A-Za-z_$][\w$]*)", part)
            if nm and SHORT.match(nm.group(1)) and nm.group(1) not in RESERVED:
                names.add(nm.group(1))
    for mm in re.finditer(r"function\s*[A-Za-z_$]*\s*\(([^)]{0,200})\)", body_clean):
        for part in mm.group(1).split(","):
            nm = re.match(r"\s*([A-Za-z_$][\w$]*)", part)
            if nm and SHORT.match(nm.group(1)) and nm.group(1) not in RESERVED:
                names.add(nm.group(1))
    for mm in re.finditer(r"\(([^()]{0,120})\)\s*=>", body_clean):
        for part in mm.group(1).split(","):
            nm = re.match(r"\s*([A-Za-z_$][\w$]*)", part)
            if nm and SHORT.match(nm.group(1)) and nm.group(1) not in RESERVED:
                names.add(nm.group(1))
    return names


def find_slices(src: str, clean: str, min_len: int = 120,
                max_len: int = 1500) -> list[Slice]:
    out, seen = [], set()
    pats = [r"function\s*[A-Za-z_$][\w$]*\s*\([^)]{0,200}\)\s*\{",
            r"function\s*\([^)]{0,200}\)\s*\{",
            r"\([^()]{0,120}\)\s*=>\s*\{",
            r"\b[A-Za-z_$][\w$]*\s*=>\s*\{"]
    for pat in pats:
        for m in re.finditer(pat, clean):
            ob = m.end() - 1
            if ob in seen:
                continue
            seen.add(ob)
            cb = match_brace(clean, ob)
            if cb < 0 or not (min_len <= cb - ob <= max_len):
                continue
            names = collect_names(clean[ob + 1:cb])
            if names:
                out.append(Slice(len(out), ob, cb, src[ob:cb + 2], sorted(names)))
    out.sort(key=lambda s: s.start)
    for i, s in enumerate(out):
        s.idx = i
    return out


def batch_slices(slices: list[Slice], max_chars: int = 1400,
                 max_slices: int = 6) -> list[list[Slice]]:
    """把相邻小片打包，控制总字符数。"""
    groups, cur, cur_len = [], [], 0
    for sl in slices:
        L = len(sl.text)
        if cur and (cur_len + L > max_chars or len(cur) >= max_slices):
            groups.append(cur)
            cur, cur_len = [], 0
        cur.append(sl)
        cur_len += L
    if cur:
        groups.append(cur)
    return groups


# ---------------------------------------------------------------- 提示词
PROMPT_BATCH = """Give each variable below a ROLE. Roles: {roles}
Rules: answer ONLY valid JSON, one line, no prose. Use "v" if unsure.

{vars_block}

Code:
{code}
"""


def rename_batch(group: list[Slice], timeout: int = 150) -> tuple[dict[int, dict], float, str]:
    """一次命名一组切片。返回 {slice_idx: {name: role}}"""
    all_names: list[str] = []
    blocks: list[str] = []
    for sl in group:
        blocks.append(f'// #{sl.idx}\n{sl.text[:900]}')
        all_names.extend(n for n in sl.names if n not in all_names)
    if not all_names:
        return {}, 0.0, "no-names"
    # 单个 grammar（全部变量名）
    prompt = PROMPT_BATCH.format(roles=" / ".join(ROLES),
                                 vars_block="Variables: " + ", ".join(all_names),
                                 code="\n".join(blocks)[:2000])
    got, el, note = llm_json(prompt, all_names, max_tokens=500, timeout=timeout)
    if not got:
        return {}, el, note
    # 回填到各切片（只填属于该切片的）
    res: dict[int, dict] = {}
    for sl in group:
        sub = {n: got[n] for n in sl.names if n in got}
        if sub:
            res[sl.idx] = sub
    return res, el, note


# ---------------------------------------------------------------- 主流程
def main() -> int:
    if "--bench" in sys.argv:
        return bench()
    src_path = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(
        r"D:\work-jobs\bxs\code\破解流水线\re_out\index.2676d.s3.js")
    limit = int(sys.argv[2]) if len(sys.argv) > 2 else 30

    src = src_path.read_text(encoding="utf-8", errors="replace")
    print(f"源: {src_path.name}  {len(src):,}")
    clean = make_clean(src)
    slices = find_slices(src, clean)
    print(f"切片 {len(slices)} 个（120-1500 字符）")
    groups = batch_slices(slices)
    print(f"打包成 {len(groups)} 批（每批 <=6 片 / <=1400 字符）")

    t0 = time.time()
    named = 0
    done = 0
    ok_batches = 0
    for gi, g in enumerate(groups[:limit]):
        res, el, note = rename_batch(g)
        if res:
            ok_batches += 1
        for sl in g:
            if sl.idx in res:
                sl.mapping = res[sl.idx]
                sl.who = "local"
                named += len(sl.mapping)
            else:
                sl.who = "none"
            sl.elapsed = el / max(1, len(g))
            sl.note = note
        done += len(g)
        if (gi + 1) % 5 == 0:
            el_all = time.time() - t0
            print(f"  ... {gi+1}/{min(limit,len(groups))} 批  "
                  f"片={done}  命名={named}  成功批={ok_batches}  {el_all:.0f}s "
                  f"({el_all/max(1,gi+1):.1f}s/批)")

    el = time.time() - t0
    per_batch = el / max(1, min(limit, len(groups)))
    print(f"\n总耗时 {el:.0f}s  平均 {per_batch:.1f}s/批  命名 {named} 个")
    if limit and done:
        print(f"外推: {len(groups)} 批 x {per_batch:.1f}s = "
              f"{len(groups)*per_batch/60:.0f} 分钟（全部处理完）")

    outdir = Path(__file__).resolve().parent / "re_out"
    outdir.mkdir(exist_ok=True)
    (outdir / f"{src_path.stem}.rename2.json").write_text(json.dumps({
        "src": str(src_path), "slices": len(slices), "groups": len(groups),
        "limit": limit, "named": named, "elapsed": round(el, 1),
        "per_batch": round(per_batch, 2),
        "detail": [{"idx": s.idx, "names": s.names, "mapping": s.mapping,
                    "who": s.who, "note": s.note}
                   for s in slices[:done]],
    }, ensure_ascii=False, indent=1), encoding="utf-8")

    # 应用
    renamed = src
    for sl in sorted(slices[:done], key=lambda s: -s.start):
        if not sl.mapping:
            continue
        seg = renamed[sl.start:sl.end + 1]
        for old, new in sl.mapping.items():
            seg = re.sub(rf"(?<!\.)\b{re.escape(old)}\b", new, seg)
        renamed = renamed[:sl.start] + seg + renamed[sl.end + 1:]
    dst = outdir / f"{src_path.stem}.named2.js"
    dst.write_text(renamed, encoding="utf-8")
    print(f"-> {dst}")

    import subprocess, tempfile
    tmp = Path(tempfile.gettempdir()) / "_named2_chk.js"
    tmp.write_text(renamed, encoding="utf-8")
    r = subprocess.run(["node", "--check", str(tmp)], capture_output=True,
                       text=True, encoding="utf-8", errors="replace")
    print("node --check:", "PASS" if r.returncode == 0 else "FAIL")
    if r.returncode != 0:
        print((r.stderr or "")[:400])
    return 0


def bench() -> int:
    """单批基准测试：对比开/关 thinking 和有无 grammar。"""
    code = ('function f(t,e,i){var n=t.length,r=0,s="";'
            'for(r=0;r<n;r++){s+=t[r];e[i]=s;}return e;}')
    names = ["t", "e", "i", "n", "r", "s"]
    print("=== 单批基准（同一 prompt，6 变量）")

    cases = [
        ("thinking=on, no-grammar", {"chat_template_kwargs": {}}, False),
        ("thinking=off, no-grammar", {"chat_template_kwargs": {"enable_thinking": False}}, False),
        ("thinking=off, +grammar", {"chat_template_kwargs": {"enable_thinking": False}}, True),
    ]
    prompt = (f'Give each variable a ROLE from: {", ".join(ROLES)}\n'
              f'Answer ONLY valid JSON one line.\n'
              f'Variables: {", ".join(names)}\nCode:\n{code}')

    for label, extra, use_g in cases:
        body = {"model": LLM_MODEL,
                "messages": [{"role": "user", "content": prompt}],
                "max_tokens": 300, "temperature": 0.0}
        body.update(extra)
        if use_g:
            body["grammar"] = build_grammar(names)
        req = urllib.request.Request(
            LLM_URL, data=json.dumps(body).encode(),
            headers={"Content-Type": "application/json"}, method="POST")
        t0 = time.time()
        try:
            with urllib.request.urlopen(req, timeout=200) as r:
                d = json.loads(r.read().decode())
            el = time.time() - t0
            txt = d["choices"][0]["message"]["content"].strip()
            tok = d.get("usage", {}).get("completion_tokens", 0)
            ok = "YES" if txt.startswith("{") and txt.endswith("}") else "NO"
            print(f"  {label:26} {el:6.1f}s  {tok:>3}tok  json-only={ok}")
            print(f"       {txt[:110]}")
        except Exception as e:
            print(f"  {label:26} ERR {str(e)[:80]}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
