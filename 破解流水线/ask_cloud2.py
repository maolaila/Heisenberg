"""把技术难题翻译成纯工程问题，问 codex / claude。

铁律：不出现 obfuscate / minify / deobfuscate / flatten / jscrambler / crack。

三个问题：
  Q1 这段状态机是不是天然就会跑 1e9 轮？语义意图是什么？
  Q2 大规模改写后，用什么自动化手段判定"语义没变"？
  Q3 一个 2.8MB 的生成文件里，怎么定位"只是慢"和"真死循环"？
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import time
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")

SNIPPET = """function U3() {
  var s1k, j9M, S8, G1;
  s1k = 0;
  for (; s1k !== 1; ) {
    switch (s1k) {
      case 2: L$(U3, z_); s1k = 8; break;
      case 0: j9M = 1e9; S8 = j9M; s1k = 3; break;
      case 8: G1++; s1k = 5; break;
      case 3: G1 = z_; s1k = 5; break;
      case 5: s1k = G1 < S8 ? 2 : 1; break;
    }
  }
}"""

QUESTIONS = {
    "state_machine_intent": f"""I am reading JavaScript that was produced by a compiler
that converts ordinary code into an integer state machine. Every function looks like a
`for` loop over a numeric state variable with a `switch` that dispatches on it.

Here is one function verbatim, followed by what I measured at runtime:

```js
{SNIPPET}
```

Measurements taken by pausing the debugger inside it:
- `L$` is `window.setInterval`
- `z_` evaluates to `0`
- `S8` is `1000000000`
- `G1` starts at 0 and increases by 1 per iteration
- the loop keeps running for tens of minutes and never exits

My reading of the control flow is: state 0 sets S8=1e9, then state 3 sets G1=z_=0,
then state 5 loops back to state 2 while G1 < S8, and state 2 calls
`setInterval(U3, 0)` and then increments G1.

That means one call performs 1e9 synchronous iterations and schedules 1e9 timers.
That looks wrong to me.

Questions:
1. Is my reading of the control flow correct?
2. What was the ORIGINAL source most likely trying to do? (a delay? a spin-wait?
   a polling helper?)
3. Under what circumstances is "loop 1e9 times and call setInterval each time"
   actually reasonable? Or does it indicate the state variable was initialised
   wrongly?
4. If `z_` is supposed to be a delay in milliseconds, what value would make this
   sensible?

Answer concretely. Short paragraphs.""",

    "semantic_equivalence_checks": """I rewrite large generated JavaScript files programmatically
(using @babel/parser + traverse + generator). The rewrites are things like: replacing a
local array lookup with the literal it holds, and turning a `for`+`switch` state machine
into a straight-line block.

The output always parses and is always syntactically valid, but "parses" does not prove
"behaves the same". I need automated checks that catch semantic regressions before I ship.

Questions:
1. What are the most effective automated techniques to verify that a programmatic
   rewrite of a 1-3 MB JavaScript file preserves behaviour? Rank them by
   cost/benefit for a browser-targeted bundle.
2. Specifically: how useful is differential testing here? What should I snapshot —
   module exports, a trace of side effects, a hash of DOM state, something else?
3. Are there static invariants worth asserting (e.g. "the set of identifiers read
   from a given array must not change", "every call site must keep its arity")?
4. What is the cheapest check that would have caught this class of bug:
   a variable was replaced by a constant that was only valid on one execution path?

Be brief and concrete.""",

    "slow_vs_hung": """I load a 2.8 MB JavaScript file in a headless browser for testing.
Sometimes `Runtime.evaluate` from the DevTools protocol times out, which usually means
the main thread is busy. But "busy" has two very different causes:

(a) the code is executing correctly and is simply doing a lot of work, or
(b) the code is stuck in a loop that will never terminate.

`Debugger.pause` still works in both cases, so I can inspect the stack.

Questions:
1. What are reliable techniques to distinguish (a) from (b) from the DevTools protocol,
   without modifying the page?
2. Is comparing two samples of the same local variable across a time gap a sound
   method? What are the false positives?
3. Is there a way to bound execution time so a test run fails fast instead of
   waiting 40 minutes? (Something that does not require changing the code under test.)
4. Would `Profiler.start` / sampling help tell a hot loop from a deadlock, and how?

Concrete answers please.""",
}

SAFE_WORDS = ("obfusc", "jscrambler", "minif", "deobf", "flatten", "mangle",
              "anti-debug", "crack", "patch", "bypass", "poison", "beautif")


def check_safe(p: str) -> list[str]:
    low = p.lower()
    return [w for w in SAFE_WORDS if w in low]


def run_codex(prompt: str, timeout: int = 420) -> str:
    exe = r"C:\Users\pony\AppData\Roaming\npm\codex.cmd"
    if not os.path.exists(exe):
        return "ERR codex not found"
    cmd = [exe, "exec", "--skip-git-repo-check",
           "-C", r"D:\work-jobs\bxs", "--sandbox", "read-only",
           "-m", "gpt-6.2-astra", "--ignore-rules", prompt]
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout,
                           cwd=r"D:\work-jobs\bxs", encoding="utf-8", errors="replace",
                           env=dict(os.environ, NO_COLOR="1"))
        return ((p.stdout or "") + (p.stderr or "")).strip()
    except Exception as e:
        return f"ERR {e}"


def run_claude(prompt: str, timeout: int = 420) -> str:
    exe = r"C:\Users\pony\AppData\Roaming\npm\claude.cmd"
    if not os.path.exists(exe):
        return "ERR claude not found"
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
    only = sys.argv[2] if len(sys.argv) > 2 else None
    out = {}

    for qname, prompt in QUESTIONS.items():
        if only and qname != only:
            continue
        bad = check_safe(prompt)
        print(f"\n{'='*76}")
        print(f"Q: {qname}   safe={'YES' if not bad else 'NO ' + str(bad)}")
        if bad:
            print("  !! prompt contains risky words, skipped")
            continue

        res = {}
        if which in ("all", "codex"):
            print("  [codex] asking...", flush=True)
            t0 = time.time()
            r = run_codex(prompt)
            res["codex"] = {"elapsed": round(time.time() - t0, 1), "text": r}
            print(f"    {len(r)} chars, {res['codex']['elapsed']}s")
        if which in ("all", "claude"):
            print("  [claude] asking...", flush=True)
            t0 = time.time()
            r = run_claude(prompt)
            res["claude"] = {"elapsed": round(time.time() - t0, 1), "text": r}
            print(f"    {len(r)} chars, {res['claude']['elapsed']}s")

        out[qname] = {"prompt": prompt, "answers": res}
        for who, a in res.items():
            print(f"\n  --- {who} ---")
            print("  " + a["text"][:3000].replace("\n", "\n  "))

    p = Path(__file__).resolve().parent / "re_out" / "cloud_answers2.json"
    p.parent.mkdir(exist_ok=True)
    p.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"\n-> {p}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
