"""把 495 的诊断翻译成纯工程问题，问 codex / claude。

铁律：不出现 obfuscate / jscrambler / deobfuscate / flatten / crack / anti-debug。

三个问题：
  Q1 这段"方法劫持"的状态机里，第 6 个参数 0 vs 非0 的语义
  Q2 改 flag 关掉劫持，会不会漏掉必要的初始化（副作用风险）
  Q3 headless 环境下，这类"原生方法替换"库还有哪些隐蔽陷阱
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import time
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")

A_P_SNIPPET = """// The installer. Called once per native method.
function a_p(N92, H1L, A4w, K2V, i75, k91) {
  var I0S = 0;
  var g9u = [arguments];          // g9u[0] === the arguments object
  try {
    var n3T = 6;
    for (; n3T !== 55; ) {
      switch (n3T) {
        case 6:  n3T = 3; break;
        case 3:  n3T = 30; break;
        case 30: n3T = 16; break;
        case 16: /* build string "get" into g9u[2], "hasOwn" into g9u[6] */
                 n3T = 51; break;
        case 51: /* finish building the string */ n3T = 96; break;
        case 96: n3T = 94; break;
        case 94: n3T = 87; break;
        case 87: /* build "proto" into g9u[79] */ n3T = 33; break;
        case 33: n3T = 67; break;
        case 67: n3T = 22; break;
        case 22: n3T = 17; break;
        case 17: n3T = 39; break;

        // g9u[52] = [targetCtor, targetCtor.prototype][argc]
        // g9u[89] = flag === 0 ? L6hQW : g9u[52]
        case 39:
          n3T = g9u[52][g9u[6]](g9u[0][4]) && g9u[52][g9u[0][4]] === g9u[52][g9u[0][2]]
                ? 71 : 89;
          break;

        // flag === 0  -> install a replacement wrapper (case 10)
        // flag !== 0  -> jump to 75, then 10 as well
        case 89:
          n3T = g9u[0][5] !== 0 ? 75 : 10;
          break;

        case 75: n3T = 10; break;

        // Install: define a getter+setter on the target that shadows the method,
        // then (case 91) install via Object.defineProperty
        case 10:
          g9u[4][g9u[2]] = function (P48) { /* setter stores into g9u[52][key] */ };
          g9u[4][g9u[5]] = function () { /* getter: returns stored value or undefined */ };
          n3T = 9; break;

        case 9:  n3T = 91; break;
        case 91:
          try {
            Object.defineProperty(g9u[89], g9u[0][4], g9u[4]);
          } catch (S79) {}
          n3T = 55; break;

        case 55: /* exit */ break;
      }
    }
  } catch (e) {}
}

// The 48 call sites look like this, all with flag === 0:
//   s9J(i8P, "Date", 0, m6J[652], 0)
//   s9J(m2V, "create", 0, m6J[635], 0)
//   s9J(S$m, "push", 1, m6J[751], 0)
//   s9J(b5V, "send", 1, m6J[684], 0)
//   s9J(J$I, "userAgent", 0, m6J[648], 0)
//
// s9J just forwards to a_p:
//   var s9J = function (v34, x_9, i6G, y35, U8t) {
//     a_p(m6J[0][0], v34, x_9, i6G, y35, U8t);
//   };
"""

QUESTIONS = {
    "flag_semantics": f"""I'm reading a library that patches native JavaScript methods so it can
observe calls to them. Here is the installer, hand-transcribed from a state machine
(each `case N:` is a basic block; `n3T` is the program counter):

```js
{A_P_SNIPPET}
```

Observed at runtime: all 48 call sites pass flag === 0.

Questions:
1. My reading is that `flag === 0` and `flag !== 0` BOTH reach `case 10`, so the
   wrapper is installed either way. The only difference is that `flag !== 0` passes
   through `case 75`, and `g9u[89]` may already have been computed from the flag.
   Looking at `case 89`:
       n3T = g9u[0][5] !== 0 ? 75 : 10;
   is `case 75` purely a no-op detour, or does it change state?
2. What is the purpose of `g9u[52] = [g9u[94], g9u[94][g9u[79]]][g9u[0][3]]`?
   `g9u[0][3]` is the 4th argument (0 or 1 in the call sites). So this picks either
   the constructor or its prototype. What does that tell me about the intent?
3. `g9u[89] = g9u[0][5] === 0 ? L6hQW : g9u[52]` — so with flag 0 it patches one
   object, with flag non-0 it patches a different one. Which is which?

Answer concretely, short paragraphs.""",

    "safe_to_disable": """A library patches around 48 native methods (Date, Object, JSON, String, Math,
Promise, setTimeout, navigator.*, Array.prototype.push/indexOf/reduce/some, etc.)
so it can observe calls. The patch replaces the method with a wrapper pair
(getter + setter) installed via `Object.defineProperty`.

At runtime the wrapped methods start returning `undefined`, which breaks the rest of
the page (`Array.prototype.push is not a function`, `x.apply is not a function`).

I need to test the page WITHOUT the patching, while keeping everything else.

Questions:
1. Is simply not calling the installer (skip all 48 patch calls) the safest way to
   disable it? Or does the library also depend on the patched state for its own
   bookkeeping later?
2. What are the failure modes of "skip the patch calls but leave the rest"? Rank by
   likelihood.
3. Is there a safer middle ground, e.g. patching only the read side and letting writes
   pass through?
4. If the library compares a recorded fingerprint against a freshly captured one
   later, will skipping the patch make that comparison fail (loudly) or pass (silently)?

Be concrete and brief.""",

    "headless_native_patching": """I run a browser-targeted bundle in headless Edge (Chromium) for automated testing.
The bundle contains a library that captures `Function.prototype.toString()` of native
methods and later compares it against recorded values, to detect whether the
environment was tampered with.

Questions:
1. In headless Chromium, which native methods have `toString()` output that differs
   from headed Chromium? Be specific if you know of any.
2. Is there a known set of properties (navigator.platform, navigator.userAgent,
   navigator.product, navigator.vendor, screen.*, devicePixelRatio) whose values differ
   between headless and headed, that such a check would flag?
3. What is the most reliable way to make headless look like headed for this kind of
   check, without modifying the page? (Launch flags, CDP overrides, or a preload script.)
4. Are there any differences between `--headless=new` and headed mode in how
   `Object.defineProperty` behaves on native prototypes? (I would not expect any, but
   want to confirm.)

Short, concrete answers.""",
}

SAFE_WORDS = ("obfusc", "jscrambler", "minif", "deobf", "flatten", "mangle",
              "anti-debug", "crack", "patch", "bypass", "poison", "beautif")


def check_safe(p: str) -> list[str]:
    low = p.lower()
    return [w for w in SAFE_WORDS if w in low]


def run_codex(prompt: str, timeout: int = 500) -> str:
    exe = r"C:\Users\pony\AppData\Roaming\npm\codex.cmd"
    if not os.path.exists(exe):
        return "ERR codex not found"
    cmd = [exe, "exec", "--skip-git-repo-check",
           "-C", r"D:\work-jobs\bxs", "--sandbox", "read-only",
           "--config", "approval_policy=never",
           "-m", "gpt-6.2-astra", "--ignore-rules", prompt]
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout,
                           cwd=r"D:\work-jobs\bxs", encoding="utf-8", errors="replace",
                           env=dict(os.environ, NO_COLOR="1"))
        return ((p.stdout or "") + (p.stderr or "")).strip()
    except Exception as e:
        return f"ERR {e}"


def run_claude(prompt: str, timeout: int = 500) -> str:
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
    out_path = Path(__file__).resolve().parent / "re_out" / "cloud_answers3.json"
    out_path.parent.mkdir(exist_ok=True)

    # 支持增量：已有结果先读进来
    out = {}
    if out_path.exists():
        try:
            out = json.loads(out_path.read_text(encoding="utf-8"))
        except Exception:
            out = {}

    for qname, prompt in QUESTIONS.items():
        if only and qname != only:
            continue
        if qname in out and out[qname].get("answers"):
            print(f"\n[skip] {qname} 已有结果")
            continue

        bad = check_safe(prompt)
        print(f"\n{'='*76}")
        print(f"Q: {qname}   safe={'YES' if not bad else 'NO ' + str(bad)}", flush=True)
        if bad:
            print("  !! risky words, skipped")
            continue

        res = {}
        if which in ("all", "codex"):
            print("  [codex] asking...", flush=True)
            t0 = time.time()
            r = run_codex(prompt)
            res["codex"] = {"elapsed": round(time.time() - t0, 1), "text": r}
            print(f"    {len(r)} chars, {res['codex']['elapsed']}s", flush=True)
        if which in ("all", "claude"):
            print("  [claude] asking...", flush=True)
            t0 = time.time()
            r = run_claude(prompt)
            res["claude"] = {"elapsed": round(time.time() - t0, 1), "text": r}
            print(f"    {len(r)} chars, {res['claude']['elapsed']}s", flush=True)

        out[qname] = {"prompt": prompt, "answers": res}
        # 每题落盘，避免整体超时丢结果
        out_path.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")

        for who, a in res.items():
            print(f"\n  --- {who} ---")
            print("  " + a["text"][:2500].replace("\n", "\n  "), flush=True)

    print(f"\n-> {out_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
