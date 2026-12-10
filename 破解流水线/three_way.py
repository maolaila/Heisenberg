"""三家命名对照：本地 35B vs codex vs claude。

用同一批切片（10 个，含真实混淆代码），三家各命名一次，
比对：JSON 合法率、角色分布一致性、耗时。

关键：这是 A 模式的极端案例——把代码给模型起名，本身不带安全语义。
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import semantic_rename2 as sr2

ROALES = sr2.ROLES
SRC = Path(r"D:\work-jobs\bxs\code\破解流水线\re_out\index.2676d.s3.js")
OUT = HERE / "re_out" / "three_way.json"

src = SRC.read_text(encoding="utf-8", errors="replace")
clean = sr2.make_clean(src)
slices = sr2.find_slices(src, clean)

# 选 8 个中等规模、变量数 3-8 的切片（够看又不太慢）
picked = [s for s in slices if 3 <= len(s.names) <= 8][:8]
print(f"选中 {len(picked)} 片：")
for s in picked:
    print(f"  #{s.idx}  {len(s.text)}字符  变量={s.names}")


def mk_prompt(chunk: list[sr2.Slice]) -> str:
    names = []
    for sl in chunk:
        names.extend(n for n in sl.names if n not in names)
    code = "\n".join(f"// #{sl.idx}\n{sl.text[:700]}" for sl in chunk)
    return (
        f"Give each variable a ROLE from: {', '.join(ROALES)}\n"
        f"Answer ONLY one-line valid JSON, no prose, no markdown.\n\n"
        f"Variables: {', '.join(names)}\n\nCode:\n{code}\n"
    )


def norm(d: dict, names: list[str]) -> dict:
    return {k: v.lower() for k, v in d.items()
            if k in names and isinstance(v, str) and v.lower() in ROALES}


def parse_json(txt: str) -> dict:
    txt = txt.strip()
    txt = re.sub(r"^```(?:json)?", "", txt).strip()
    txt = re.sub(r"```$", "", txt).strip()
    m = re.search(r"\{.*\}", txt, re.S)
    if not m:
        return {}
    try:
        return json.loads(m.group(0))
    except Exception:
        return {}


# ---------------------------------------------------------------- 三方
def run_local(prompt: str, names: list[str]) -> tuple[dict, float, str]:
    t0 = time.time()
    body = {
        "model": "qwen4",
        "messages": [{"role": "user", "content": prompt}],
        "max_tokens": 500, "temperature": 0.0,
        "chat_template_kwargs": {"enable_thinking": False},
    }
    req = urllib.request.Request(
        "http://127.0.0.1:18080/v1/chat/completions",
        data=json.dumps(body).encode(),
        headers={"Content-Type": "application/json"}, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=200) as r:
            d = json.loads(r.read().decode())
        txt = d["choices"][0]["message"]["content"]
        return norm(parse_json(txt), names), time.time() - t0, txt[:200]
    except Exception as e:
        return {}, time.time() - t0, f"ERR {e}"


def run_codex(prompt: str, names: list[str]) -> tuple[dict, float, str]:
    t0 = time.time()
    env = dict(os.environ, NO_COLOR="1")
    exe = r"C:\Users\pony\AppData\Roaming\npm\codex.cmd"
    if not Path(exe).exists():
        exe = "codex"
    cmd = [exe, "exec", "--skip-git-repo-check",
           "-C", r"D:\work-jobs\bxs", "--sandbox", "read-only",
           "-m", "gpt-6.2-astra", "--ignore-rules", prompt]
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=300,
                           env=env, encoding="utf-8", errors="replace")
        out = (p.stdout or "") + (p.stderr or "")
        return norm(parse_json(out), names), time.time() - t0, out[-300:]
    except Exception as e:
        return {}, time.time() - t0, f"ERR {e}"


def run_claude(prompt: str, names: list[str]) -> tuple[dict, float, str]:
    t0 = time.time()
    exe = r"C:\Users\pony\AppData\Roaming\npm\claude.cmd"
    if not Path(exe).exists():
        exe = "claude"
    cmd = [exe, "-p", "--permission-mode", "acceptEdits",
           "--dangerously-skip-permissions", "--output-format", "text",
           "--model", "claude-opus-5-5"]
    try:
        p = subprocess.run(cmd, input=prompt, capture_output=True, text=True,
                           timeout=300, cwd=r"D:\work-jobs\bxs",
                           encoding="utf-8", errors="replace")
        out = (p.stdout or "") + (p.stderr or "")
        return norm(parse_json(out), names), time.time() - t0, out[-300:]
    except Exception as e:
        return {}, time.time() - t0, f"ERR {e}"


results = {"slices": [s.idx for s in picked], "runs": []}

# 分 2 批，每批 4 片
for bi in range(0, len(picked), 4):
    chunk = picked[bi:bi + 4]
    names = []
    for sl in chunk:
        names.extend(n for n in sl.names if n not in names)
    prompt = mk_prompt(chunk)
    print(f"\n=== 批 {bi//4 + 1}: 片 {[s.idx for s in chunk]}  变量 {len(names)}")
    for label, fn in (("local", run_local),
                      ("codex", run_codex),
                      ("claude", run_claude)):
        d, el, ev = fn(prompt, names)
        print(f"  {label:7} {el:6.1f}s  命名 {len(d)}/{len(names)}  "
              f"{'OK' if d else 'EMPTY'}")
        if d:
            print(f"          {dict(list(d.items())[:6])}")
        else:
            print(f"          ev: {ev[:100]}")
        results["runs"].append({
            "batch": bi // 4 + 1, "who": label, "elapsed": round(el, 1),
            "names_total": len(names), "named": len(d), "mapping": d,
            "evidence": ev,
        })

OUT.write_text(json.dumps(results, ensure_ascii=False, indent=1), encoding="utf-8")

# 汇总
print(f"\n{'='*60}\n=== 汇总")
for who in ("local", "codex", "claude"):
    rs = [r for r in results["runs"] if r["who"] == who]
    tot = sum(r["names_total"] for r in rs)
    got = sum(r["named"] for r in rs)
    el = sum(r["elapsed"] for r in rs)
    print(f"  {who:7} 命名 {got}/{tot} = {got/max(1,tot)*100:5.1f}%   "
          f"总耗时 {el:6.1f}s   平均 {el/max(1,len(rs)):5.1f}s/批")
print(f"\n-> {OUT}")
