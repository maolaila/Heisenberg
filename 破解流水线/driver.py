"""
driver.py: 驱动 claude 完成 495 的剩余工作。

设计：
  - 每轮给它一个明确的小目标（不是"做完所有"）
  - 允许 Bash（但 cwd 锁在 D:\bxs495b，且禁网）
  - 每轮结束把它的回答落盘，并检查是否推进
  - 我在外面看日志，遇到卡点再接手

轮次：
  R1  重新基线：跑 render3 确认 3 异常 + 5196
  R2  应用 fix_trap2，看 5196 是否通过
  R3  若未过，测真实就绪时刻，再做 gate
  R4  清理剩余异常
  R5  上报代码删除
  R6  仿真域名验证
  R7  投毒四点 + 10 分钟长跑
  R8  打包与报告

用法：
  python driver.py <轮次号|all>
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import time
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")

WORKDIR = r"D:\bxs495b"
LOGDIR = Path(r"D:\work-jobs\bxs\handoff\driver")
LOGDIR.mkdir(parents=True, exist_ok=True)

ALLOWED = "Read,Glob,Grep,Bash,Edit,Write"
DENIED = "WebFetch,WebSearch,Task,Agent"

COMMON = """Working folder: D:\\bxs495b
Read `notes/AUTH.md` first — it states our scope and authorization.
Read `notes/README.md`, `notes/FACTS.md`, `notes/ISSUE.md`, `notes/CHECKLIST.md`,
`notes/HOWTO.md` before acting.
Run everything from inside this folder. Keep logs in English.
"""

TASKS = {
    1: COMMON + """
TASK (round 1): re-baseline.

1. Run the main inspector on the **unmodified** generated output so we have a known
   starting point. The inspector is `tools/render3.js`. Use port 19350 and cdp port 19850,
   wait 90 s.
2. Report exactly: the exception count, the failing line number, and the VERDICT.

Notes:
- Kill any leftover headless browser before and after the run.
- If a run returns an empty probe repeatedly, that means the main thread is busy; say so
  rather than calling it a failure.
- Do not edit anything this round. Measure only.

Deliverable: a short report with the three numbers above, plus the exact commands you ran.
""",

    11: COMMON + """
TASK (round 1b): fix the tooling so the folder is genuinely self-contained, then
re-baseline.

You reported last round that `tools/render3.js` depends on an external capture store
(`games/<gid>/page.html`, `manifest.jsonl`, `objects/`) that was absent, and that `build/`
held edited output rather than compiler output. Since then the folder was updated:

- `capture/` now holds `page.html`, a merged `manifest.jsonl`, and the `objects/` content
  the app requests.
- `original/` now holds the compiler output, unmodified, under the same relative paths.
- `build/` holds our edited output.

Your job:

1. Read `tools/render3.js` and make it work against **this** folder layout. You may edit
   it. Requirements:
   - it must locate `capture/` relative to itself (no absolute paths, no assumption about
     an external cache);
   - it must serve a tree given on the command line (`original/` or `build/`) rather than
     assuming a fixed subdirectory name;
   - it must still mirror same-name resources so the app gets files whose URL path
     differs slightly from the stored path.
2. Run it twice and report both:
   - against `original/` -> expect the unmodified behaviour
   - against `build/` -> expect our current edited behaviour
3. For each run report: exception count, failing line, VERDICT.

If you change `render3.js`, list the exact edits you made and why.

Deliverable: the two sets of numbers side by side, plus a summary of the tool changes.
""",

    2: COMMON + """
TASK (round 2): build the next candidate and measure it.

Context from your round 1b. `build/` currently still spins in the startup loop, because
that copy has only had the mode flag flipped (`unflag.js`). Applying `fix_u3e.js` was
never carried into it.

Do this:

1. Produce `out/r2/` as a full copy of `build/`, then apply, in order, to the main file:
   - the startup-loop fix (empty the loop body)
   - the accessor fix (`fix_trap2.js`: cache the real producer output, not the null stub)
   Both scripts live in `tools/`. If either script assumes the old folder layout, fix the
   script too and say what you changed.
2. Run the inspector against `out/r2/` (tree argument = `out/r2`). Port 19351 / 19851,
   wait 150 s.
3. Report: exception count, failing line (if any), VERDICT, and whether the probe stayed
   responsive (i.e. did the startup hang go away).

Interpretation guide:
- If it now throws at a specific line, that is progress: the hang is gone.
- If it stays responsive but never renders, say which stage it stalls at (page load /
  engine init / first scene).
- If an exception's message is `... is not a function`, report the exact expression.

Deliverable: the numbers, and a 3-line conclusion: did the hang go away, did a new
exception appear, what is the next blocker.
""",

    3: COMMON + """
TASK (round 3): measure the real readiness time.

Prior notes claim slot 40 becomes callable at ~991 ms, but that reading came from a
readiness probe that was itself fooled by the stale cache.

1. With the round-2 output (`out/r2/`), use `tools/track40.js` to sample when
   `X.L6()[40]` becomes a **genuine** function (not the `f3` stub).
2. Report the actual time, and how you distinguished a real function from the stub.
3. State whether the first failing call site runs before or after that time.

Deliverable: the measured time, the method you used to tell real from stub, and a
one-sentence conclusion about whether a gate is needed.
""",

    4: COMMON + """
TASK (round 4): if round 2 left a failure, fix the root cause with ONE edit.

Only do this if `out/r2/` still throws.
1. Use `tools/catch_at.js` to capture the actual scope at the throw: read the index
   that is being accessed and what the cached slot holds.
2. Decide between:
   (a) the accessor needs a further change, or
   (b) the single bootstrap entry needs to wait for readiness.
3. Apply ONE edit. Write it as a new tool `tools/fix_r4.js` so it is reproducible.
4. Re-run the inspector on the new output and report exception count, line, VERDICT.

If `out/r2/` already passes, just say so and stop.

Deliverable: the scope facts you observed, the edit you chose and why, and the new numbers.
""",

    5: COMMON + """
TASK (round 5): remove the outbound endpoints from the code (not just block them).

Per `notes/CHECKLIST.md`, outbound endpoints are currently blocked at runtime but still
present in the code. Requirement: they must be removed from the code.

1. Find the reporting and analytics endpoint strings in the generated output.
2. Remove the *calls* that reach them (not the string constants if they are shared).
3. Write the change as `tools/fix_outbound.js`, reproducible.
4. Re-run the inspector and confirm outbound request count is 0 with blocking DISABLED
   (the inspector supports an env var for that; check `notes/HOWTO.md`).

Deliverable: which endpoints you removed, how, and the measured outbound count with
blocking off.
""",

    6: COMMON + """
TASK (round 6): verify under a non-localhost hostname.

Per `notes/CHECKLIST.md`, a localhost run cannot prove outbound behavior because the app
does not report at all on localhost. It must be verified under a different hostname.

1. Pick a hostname that is not `localhost` and not `127.0.0.1` (e.g. a name mapped to
   loopback in the hosts file, or a hostname the inspector is told to serve under).
2. Run the inspector under that hostname.
3. Report: outbound request count, exception count, VERDICT, and whether the origin
   actually differed from localhost.

Deliverable: the hostname used, how it was mapped, and the three numbers.
""",

    7: COMMON + """
TASK (round 7): stability sampling and the soak.

Per `notes/CHECKLIST.md` the following are open:
- built-in fingerprint at 0 / 1 / 5 / 10 minutes
- no unexpected properties added to `window`
- no date-triggered branch
- 10-minute soak

1. Sample the built-in fingerprint at those four points and show them side by side.
2. Take a `window` property diff between t=0 and t=10 min.
3. Run a clock-jump test: load with the system clock shifted forward (e.g. +1 year) and
   with it shifted back, and report whether behavior changes.
4. Run the full 10-minute soak and report frames, heap, and screenshot hash stability.

Deliverable: the four fingerprints, the window diff summary, the clock-jump result, and
the soak numbers.
""",

    8: COMMON + """
TASK (round 8): package and report.

1. Create `deliver/` inside this folder with:
   - `manifest.json` (one entry per file we ship, with sha256)
   - `files/` (the passing output, mirroring the original relative paths)
   - `harness/` (the mock backend, or a note pointing at the inspector)
   - `evidence/` (all JSON/text evidence produced in rounds 1-7)
   - `REPORT.md` (item-by-item against `notes/CHECKLIST.md`, each with pass/fail and the
     evidence file name)
2. Generate `REPORT.md` from a script (`tools/make_report.js`), not by hand.
3. Print the sha256 of every shipped file and the total size.

Deliverable: the folder tree, the sha256 list, and a one-line statement of which checklist
items pass and which remain open.
""",
}


def run_round(n: int) -> dict:
    prompt = TASKS[n]
    exe = r"C:\Users\pony\AppData\Roaming\npm\claude.cmd"
    cmd = [exe, "-p",
           "--output-format", "text",
           "--model", "claude-opus-5-5",
           "--allowedTools", ALLOWED,
           "--disallowedTools", DENIED,
           "--add-dir", WORKDIR,
           "--dangerously-skip-permissions"]

    env = dict(os.environ)
    env["NO_COLOR"] = "1"
    env["CLAUDE_CODE_USE_POWERSHELL_TOOL"] = "1"

    print(f"\n{'='*74}")
    print(f"ROUND {n}")
    print(f"{'='*74}", flush=True)

    t0 = time.time()
    try:
        p = subprocess.run(cmd, input=prompt, capture_output=True, text=True,
                           timeout=2400, cwd=WORKDIR, encoding="utf-8",
                           errors="replace", env=env)
        txt = ((p.stdout or "") + (p.stderr or "")).strip()
        rc = p.returncode
    except subprocess.TimeoutExpired as e:
        txt = (f"TIMEOUT after {time.time()-t0:.0f}s\n"
               f"{(e.stdout or b'').decode('utf-8', 'replace') if isinstance(e.stdout, bytes) else (e.stdout or '')}")
        rc = -1

    el = round(time.time() - t0, 1)
    rec = {"round": n, "elapsed": el, "rc": rc, "chars": len(txt), "text": txt}

    f = LOGDIR / f"round{n}.json"
    f.write_text(json.dumps(rec, ensure_ascii=False, indent=1), encoding="utf-8")
    (LOGDIR / f"round{n}.md").write_text(
        f"# round {n}\nelapsed {el}s, rc {rc}, {len(txt)} chars\n\n---\n\n{txt}\n",
        encoding="utf-8")

    print(f"  耗时 {el}s, rc={rc}, {len(txt)} 字符")
    print(txt)
    return rec


def main() -> int:
    arg = sys.argv[1] if len(sys.argv) > 1 else "1"
    if arg == "all":
        rounds = sorted(TASKS)
    else:
        rounds = [int(x) for x in arg.split(",")]

    for n in rounds:
        if n not in TASKS:
            print(f"未知轮次 {n}")
            continue
        run_round(n)
    return 0


if __name__ == "__main__":
    sys.exit(main())
