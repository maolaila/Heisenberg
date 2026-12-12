"""
派活给 claude：实现它自己提出的观察器方案。

任务：
  1. 写 tools/ns_observe.js（前置注入脚本）
  2. 集成到 render3.js 的注入链
  3. 跑一次，拿到 111 个键的真实解析结果
  4. 按 MISSING / THROWS / ok 分类，写报告

要求它给出可运行的代码，不要建议。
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

WORKDIR = r"D:\bxs495b"
LOGDIR = Path(r"D:\work-jobs\bxs\handoff\driver")
LOGDIR.mkdir(parents=True, exist_ok=True)
MAX_ROUNDS = 10
ROUND_TIMEOUT = 3000
TOTAL_BUDGET = 6 * 3600

FIRST = r"""Working folder: D:\bxs495b — read `notes/AUTH.md` first.

## Background

This is a generated Cocos web bundle. A lookup table (a function used as a container, call it
`NS`; in the code it is named `L6hQW`) carries ~111 short opaque keys installed via
`Object.defineProperty(NS, k, {configurable:true, enumerable:false, get:...})`.
The bundle's own getters resolve each key; we do NOT need to re-derive the key→method mapping.

Current best artifact: `out/r50` — page alive, all built-ins intact (`bi=111111111`),
exactly ONE exception: `TypeError: object is not a function at Array.reduce` at
`app/assets/main/index.83574.js:1:1776`.

Our attempts to replace the bundle's own bridge with our own (host-style, proto-aware,
uncurry + explicit owner table) all fail in different ways. **The conclusion we reached:
stop rebuilding the bridge. Use the bundle's own resolver and fix the environment instead.**

## Your task

You previously proposed this exact approach:

1. Inject an **observe-only** `Object.defineProperty` before the bundle loads; count which
   object receives many non-enumerable getter installs — that object is `NS`. Pass every
   call through untouched.
2. Restore the original `Object.defineProperty` right after load.
3. Enumerate `Object.getOwnPropertyNames(NS)` and read each key once.
4. Identify each result **by function identity** against an index of known natives
   (build the index from `Reflect.ownKeys` of each root and its prototype, using
   `Reflect.getOwnPropertyDescriptor(...).value` so getters are not triggered).
   Fall back to `fn.name` for bound/uncurried functions.
5. Report every key as `MISSING` / `THROWS:<msg>` / the identified native name.

Implement it and run it. Deliver:

- `tools/ns_observe.js` — the preload script.
- A way to run it: either wire it into `tools/render3.js` via
  `Page.addScriptToEvaluateOnNewDocument`, or a small standalone runner. Whatever is
  simplest; state which you chose.
- `notes/NS-REPORT.md` — the classification: how many keys resolved, how many `MISSING`,
  how many `THROWS`, and the identified natives for the keys that matter.
- `evidence/ns-report.json` — the raw key → identity map.

## Then act on the report

For every `MISSING` or `THROWS` key, decide whether the cause is:
(a) a missing global in the headless environment (e.g. `XMLHttpRequest` absent) — fix the
    environment by providing a shim before the bundle loads;
(b) a prototype method that differs in headless — shim it;
(c) something else — say what.

Then re-run against `out/r50` and report whether the `reduce` exception is gone, and what the
next blocker is (if any).

## Ground rules

- Everything inside D:\bxs495b. No external paths.
- `@babel/*` is not vendored; use Node's `vm` for syntax checks.
- One headless browser at a time. Kill `msedge` before and after each run.
  `render3.js <tree> <port> <cdpPort> <label> [waitSec]`.
- Never claim a result without a measurement. Otherwise write `open` and name what is missing.
- Append one line per milestone to `notes/PROGRESS.md`:
  `<ISO time> | <milestone> | <number or verdict> | <evidence file>`.
- Do not modify `original/`. Keep every `out/rX`.
- Do NOT rewrite the 125 call sites and do NOT replace the bundle's bridge. Observation and
  environment shims only, unless you prove a source edit is unavoidable.

## Signal
End each response with exactly one of:
`<STATUS>WORKING</STATUS>`
`<STATUS>DONE</STATUS>`      (report produced, MISSING/THROWS acted on, next blocker named)
`<STATUS>BLOCKED</STATUS>`   (also write notes/BLOCKED.md)

First paragraph: state what you will inject and where. Then do it.
"""

NEXT = r"""Continue. Next concrete step. Append to notes/PROGRESS.md per milestone. End with STATUS."""


def call(args, prompt, timeout):
    exe = r"C:\Users\pony\AppData\Roaming\npm\claude.cmd"
    cmd = [exe, "-p", "--output-format", "text", "--model", "claude-opus-5-5",
           "--allowedTools", "Read,Glob,Grep,Bash,Edit,Write",
           "--disallowedTools", "WebFetch,WebSearch,Task,Agent",
           "--add-dir", WORKDIR, "--dangerously-skip-permissions"] + args
    env = dict(os.environ)
    env["NO_COLOR"] = "1"
    env["CLAUDE_CODE_USE_POWERSHELL_TOOL"] = "1"
    try:
        p = subprocess.run(cmd, input=prompt, capture_output=True, text=True,
                           timeout=timeout, cwd=WORKDIR, encoding="utf-8",
                           errors="replace", env=env)
        return ((p.stdout or "") + (p.stderr or "")).strip(), p.returncode
    except subprocess.TimeoutExpired as e:
        b = e.stdout or ""
        if isinstance(b, bytes):
            b = b.decode("utf-8", "replace")
        return f"{b}\n<STATUS>TIMEOUT</STATUS>", -1


def st(t):
    m = re.search(r"<STATUS>(\w+)</STATUS>", t)
    return m.group(1) if m else "NONE"


def main():
    t0 = time.time()
    log = []
    for r in range(1, MAX_ROUNDS + 1):
        spent = time.time() - t0
        if spent > TOTAL_BUDGET:
            print(f"预算用尽 {spent/3600:.1f}h"); break
        if r == 1:
            args, prompt, label = [], FIRST, "observe-initial"
        else:
            args, prompt, label = ["--continue"], NEXT, f"cont{r}"
        print(f"\n{'='*74}\nROUND {r} ({label})  已用 {spent/60:.0f}min\n{'='*74}", flush=True)
        txt, rc = call(args, prompt, ROUND_TIMEOUT)
        s = st(txt)
        log.append({"round": r, "rc": rc, "status": s, "chars": len(txt), "text": txt})
        (LOGDIR / f"ob-{r:02d}.md").write_text(
            f"# observe round {r} ({label})\nrc {rc} status {s} {len(txt)} chars\n\n---\n\n{txt}\n",
            encoding="utf-8")
        print(f"  rc={rc} status={s} chars={len(txt)}")
        print(txt[-3000:])
        if s in ("DONE", "BLOCKED"):
            print(f"\n>>> {s}"); break
    (LOGDIR / "observe-all.json").write_text(json.dumps(log, ensure_ascii=False, indent=1),
                                             encoding="utf-8")
    for n in ["PROGRESS.md", "NS-REPORT.md", "BLOCKED.md"]:
        p = Path(WORKDIR) / "notes" / n
        if p.exists():
            print(f"\n=== notes/{n}\n" + p.read_text(encoding="utf-8")[-3000:])
    print(f"\n总耗时 {(time.time()-t0)/60:.1f} min, {len(log)} 轮")
    return 0


if __name__ == "__main__":
    sys.exit(main())
