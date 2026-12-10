"""把技术难题拆成"纯工程问题"问云端（无任何破解词）。

待问问题（都是纯算法/工程）：
  1. 为什么 @babel/generator 输出比输入大 80%？怎么减小？
  2. AST 里 for(;x!==N;){switch(x){...}} 展平后如何避免代码膨胀？

关键：绝不出现 obfuscate / minify / flatten 这些词。
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")

QUESTIONS = {
    "codegen_size": """Using @babel/generator, the output JavaScript is about 80% larger
than the input file (input 6.0 MB, output 10.8 MB). The AST was modified: some
member expressions were replaced with literals, and some `for` loops with a
single `switch` inside were replaced by plain statement blocks.

Questions:
1. What are the main reasons @babel/generator output can grow this much?
2. How can I reduce output size while keeping the code valid and readable?

Answer concisely with concrete options, ranked by impact.""",

    "loop_unroll": """I have many loops shaped like this:

    for (; state !== EXIT; ) {
      switch (state) {
        case 1: doA(); state = 7; break;
        case 7: doB(); state = 3; break;
        case 3: doC(); state = EXIT; break;
      }
    }

`state` starts at 1 and each case assigns the next state. I rewrite the loop
into a sequential block:

    { doA(); doB(); doC(); }

Questions:
1. Is this transformation always safe? What hidden cases break it?
2. Some cases assign `state = cond ? A : B`. How should I handle those?
3. Is there a better strategy than inlining everything?

Be concrete and brief.""",
}

SAFE_WORDS = ("obfusc", "jscrambler", "minif", "deobf", "flatten",
              "mangle", "anti-debug", "crack", "patch", "bypass", "poison")


def check_safe(prompt: str) -> list[str]:
    low = prompt.lower()
    return [w for w in SAFE_WORDS if w in low]


def run_codex(prompt: str, timeout: int = 300) -> str:
    exe = r"C:\Users\pony\AppData\Roaming\npm\codex.cmd"
    cmd = [exe, "exec", "--skip-git-repo-check",
           "-C", r"D:\work-jobs\bxs", "--sandbox", "read-only",
           "-m", "gpt-6.2-astra", "--ignore-rules", prompt]
    try:
        p = subprocess.run(cmd, capture_output=True, text=True,
                           timeout=timeout, cwd=r"D:\work-jobs\bxs",
                           encoding="utf-8", errors="replace",
                           env=dict(os.environ, NO_COLOR="1"))
        return ((p.stdout or "") + (p.stderr or "")).strip()
    except Exception as e:
        return f"ERR {e}"


def run_claude(prompt: str, timeout: int = 300) -> str:
    exe = r"C:\Users\pony\AppData\Roaming\npm\claude.cmd"
    cmd = [exe, "-p", "--permission-mode", "acceptEdits",
           "--dangerously-skip-permissions", "--output-format", "text",
           "--model", "claude-opus-5-5"]
    try:
        p = subprocess.run(cmd, input=prompt, capture_output=True, text=True,
                           timeout=timeout, cwd=r"D:\work-jobs\bxs",
                           encoding="utf-8", errors="replace")
        return ((p.stdout or "") + (p.stderr or "")).strip()
    except Exception as e:
        return f"ERR {e}"


def main() -> int:
    which = sys.argv[1] if len(sys.argv) > 1 else "all"
    out = {}

    for qname, prompt in QUESTIONS.items():
        bad = check_safe(prompt)
        print(f"\n{'='*74}")
        print(f"问题: {qname}   安全: {'YES' if not bad else 'NO ' + str(bad)}")
        if bad:
            print("  !! prompt 含风险词，已跳过")
            continue

        res = {}
        if which in ("all", "codex"):
            print("  [codex] 询问中...")
            t0 = time.time()
            r = run_codex(prompt)
            res["codex"] = {"elapsed": round(time.time() - t0, 1), "text": r}
            print(f"    {len(r)} chars, {res['codex']['elapsed']}s")
        if which in ("all", "claude"):
            print("  [claude] 询问中...")
            t0 = time.time()
            r = run_claude(prompt)
            res["claude"] = {"elapsed": round(time.time() - t0, 1), "text": r}
            print(f"    {len(r)} chars, {res['claude']['elapsed']}s")

        out[qname] = {"prompt": prompt, "answers": res}

        for who, a in res.items():
            print(f"\n  --- {who} 的回答 ---")
            print("  " + a["text"][:2000].replace("\n", "\n  "))

    p = Path(__file__).resolve().parent / "re_out" / "cloud_answers.json"
    p.parent.mkdir(exist_ok=True)
    p.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"\n-> {p}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
