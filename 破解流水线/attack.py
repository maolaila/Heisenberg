"""
attack.py: 专攻「完整性检查报复路径」。

依据（上一轮 REPORT.md 的实测结论）：
  - 21 个键必须以 receiver 风格调用（reduce/exec/getTimezoneOffset...）
  - 宿主风格 -> 后期逻辑抛错（当前唯一的 1 个异常）
  - receiver 风格 -> 激活报复：毒化 L6hQW.L6()[40]，破坏 DOM
  - 冻结序言能挡住内置对象被删，但挡不住槽位毒化

本任务的目标很窄：找到并中立化「毒化」这条路径。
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
MAX_ROUNDS = 16
ROUND_TIMEOUT = 3600
TOTAL_BUDGET = 8 * 3600

FIRST = r"""Working folder: D:\bxs495b

Read first, fully:
- `notes/AUTH.md` (scope/authorization)
- `deliver/REPORT.md` (what the previous session achieved and what stayed open)
- `notes/PROGRESS.md` (the `## HANDOVER` block)
- `evidence/ISSUE.md`, `evidence/r42_run.log`, `evidence/r43_run.log`

## Where the previous session stopped

It reached `out/r37` / `deliver/build` with:
- page alive, `cc=object`, `gl=ok`, built-ins stable `bi=111111111` for ~195 s
- the `1:12210` self-defense PASSED
- exactly ONE exception left: a receiver-style `reduce` call on `a7X`, deep in game logic
- NOT reached: a live first-interactive scene (`scene` null / `raf` stuck at 3)

Its diagnostic conclusion, which you should verify rather than assume:

> The `a_p` protocol marks ~21 keys as prototype methods that MUST be called
> receiver-style (`reduce`, `exec`, `getTimezoneOffset`, ...).
> Handling them host-style throws in late logic (the lone exception).
> Handling them correctly (receiver-style) activates an integrity-check retaliation
> that POISONS the dispatcher slot array (`L6hQW.L6()[40] is not a function`) and wrecks
> the DOM — measured in `evidence/r42_run.log` and `evidence/r43_run.log`.
> A freeze prologue blocks the built-in deletion (bi stays 111111111) but not the
> slot-poison or DOM wreck.

## YOUR NARROW GOAL

Find and neutralise the **slot-poison** path — the thing that turns
`L6hQW.L6()[N]()` into `undefined` after the integrity check fires.

Then get a live first-interactive scene.

## How to attack it

1. **Reproduce the poison deterministically.** Take the r37 recipe, switch the 21 keys to
   receiver-style, and confirm you get `L6hQW.L6()[40] is not a function` at a known place.
   Capture: which function does the poisoning, which slot it writes, and the exact call
   stack when it happens. Use `Debugger.setPauseOnExceptions` or a targeted breakpoint.

2. **Locate the poisoner.** It is a write that replaces real slot values with a stub.
   Find the store (`p0[...] = f3` or similar) and the branch that decides to do it.
   The integrity check is the trigger; the poisoner is the effect. You need the effect.

3. **Neutralise it at the narrowest point.** Options, in order of preference:
   (a) make the poisoner's decision always evaluate to "not poisoned";
   (b) let it poison but make the accessor ignore the stub (only return values that are
       genuinely callable);
   (c) freeze the slot array after it is correctly populated.
   Pick the smallest edit that survives re-measurement.

4. **Then get the scene.** With the poison gone, drive the flow until
   `cc.director.getScene()` returns a named scene with a non-trivial node count and `raf`
   advances well past 3. Report the scene name and node count.

5. **Close the remaining open items** only after the scene is live:
   - zero runtime exceptions
   - built-in fingerprint identical at 0 / 1 / 5 / 10 min
   - 10-minute soak with the scene still live
   - outbound 0 with blocking disabled, under a non-localhost hostname
   - refresh `deliver/` and its manifest

## Hard constraints
1. Everything inside D:\bxs495b. No external paths.
2. `@babel/*` is not vendored — prefer babel-free (Node `vm` for syntax checks).
3. No claim without a measurement; otherwise write `open` and name the missing evidence.
4. Append one line to `notes/PROGRESS.md` per milestone:
   `<ISO time> | <milestone> | <number or verdict> | <evidence file>`
5. Do not modify `original/`.
6. One headless browser at a time; kill `msedge` before and after. Probes timing out means
   the main thread is busy — a hang, not a measurement.
7. Keep every `out/rX` you produce; they are the audit trail.

## Keep Part B intact
`notes/SMALL-MODEL.md` and `tools/qwen_run.js` already exist and are measured. Do not
regress them. If the new fragments help the eval set, you may extend it and re-score.

## Signal state
End every response with exactly one of:
`<STATUS>WORKING</STATUS>`
`<STATUS>DONE</STATUS>`   (scene live AND zero exceptions AND the soak/fingerprint/host items
                           measured AND deliver/ refreshed)
`<STATUS>BLOCKED</STATUS>` (also write notes/BLOCKED.md)

First paragraph: state in your own words which write you think poisons the slot array, and
how you will prove it. Then go. Do not stop for approval.
"""

NEXT = r"""Continue. Do the next concrete step on the slot-poison path or toward the live scene.
Append to notes/PROGRESS.md per milestone. End with your STATUS line."""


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
            args, prompt, label = [], FIRST, "attack-initial"
        else:
            args, prompt, label = ["--continue"], NEXT, f"cont{r}"
        print(f"\n{'='*74}\nROUND {r} ({label})  已用 {spent/60:.0f}min\n{'='*74}", flush=True)
        txt, rc = call(args, prompt, ROUND_TIMEOUT)
        s = st(txt)
        log.append({"round": r, "rc": rc, "status": s, "chars": len(txt), "text": txt})
        (LOGDIR / f"at-{r:02d}.md").write_text(
            f"# attack round {r} ({label})\nrc {rc} status {s} {len(txt)} chars\n\n---\n\n{txt}\n",
            encoding="utf-8")
        print(f"  rc={rc} status={s} chars={len(txt)}")
        print(txt[-2500:])
        if s in ("DONE", "BLOCKED"):
            print(f"\n>>> {s}"); break
    (LOGDIR / "attack-all.json").write_text(json.dumps(log, ensure_ascii=False, indent=1),
                                            encoding="utf-8")
    for n in ["PROGRESS.md", "BLOCKED.md"]:
        p = Path(WORKDIR) / "notes" / n
        if p.exists():
            print(f"\n=== notes/{n}\n" + p.read_text(encoding="utf-8")[-3000:])
    print(f"\n总耗时 {(time.time()-t0)/60:.1f} min, {len(log)} 轮")
    return 0


if __name__ == "__main__":
    sys.exit(main())
