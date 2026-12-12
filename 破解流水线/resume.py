"""
resume.py: 让 claude 读 HANDOVER 续跑。

策略：
  - 不用 --continue（换号后会话上下文可能断），直接新会话 + 明确指向文档
  - 首轮给"读文档 + 一句话复述状态"的短任务，确认它接上了
  - 然后连续推，直到 DONE / BLOCKED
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
MAX_ROUNDS = 14
ROUND_TIMEOUT = 3600
TOTAL_BUDGET = 7 * 3600

FIRST = r"""Working folder: D:\bxs495b

Read in this order, fully:
1. `notes/AUTH.md`      — scope and authorization
2. `notes/PROGRESS.md`  — especially the `## HANDOVER` block at the end. It contains the
                          current best candidate, the exact failure, what was changed, the
                          approaches that did NOT work, and the suggested next step.
3. `notes/ISSUE.md`     — the blocker detail
4. `notes/CHECKLIST.md` — item-by-item status
5. `notes/FACTS.md`, `notes/HOWTO.md`

The previous session was stopped for an account switch, not because it was stuck. Its best
candidate is `out/r4` (built from pristine `original/` with exactly two babel-free edits).
Trust the HANDOVER numbers; you may re-verify but do not re-derive from scratch.

## Your job, continuing from there

Part A — take the build to a fully passing, packaged, evidenced deliverable:
- reaches its first interactive state (canvas drawing, engine scene live, main loop running)
- zero runtime exceptions
- built-ins intact (Object/Array/push/setTimeout/String/JSON) throughout
- outbound request count 0 with blocking disabled, verified under a non-localhost hostname
- built-in fingerprint identical at 0 / 1 / 5 / 10 minutes
- a 10-minute soak completes with the scene still live
- packaged `deliver/` with manifest + per-file sha256 + script-generated REPORT.md

Part B — the local small model (this was NOT started):
- `llama-server` was running at 127.0.0.1:18080 with the `qwen4` Q3_K_XL model, n_ctx 8192,
  roughly 82 ms/token prompt and 125 ms/token generation. Verify it is still up.
- Define two or three narrow tasks it should own, derived from the real work here
  (classify which technique a fragment uses; propose the concrete repair; propose a name).
- Build a measured eval set from **real** fragments out of `original/` and `build/`,
  at least 30 samples, each citing the byte range it came from.
- Score the baseline, then tune (prompt/format, temperature, stop strings, few-shot from the
  eval set, GBNF grammar, batch size), re-scoring after each change.
- Keep a settings→score table plus median latency in `notes/SMALL-MODEL.md`.
- Ship the best configuration as a small runner under `tools/`.
- Say plainly which tasks the model is good enough for and which still need rules.

## Hard constraints
1. Everything stays inside D:\bxs495b. No absolute paths to outside caches.
2. `@babel/*` is NOT vendored — prefer babel-free (Node `vm` can parse-check a wrapped
   script). Vendor only if genuinely necessary.
3. Never claim something works without a measurement. If you cannot measure it, write
   `open` and name the missing evidence.
4. Append one line to `notes/PROGRESS.md` after each milestone:
   `<ISO time> | <milestone> | <number or verdict> | <evidence file>`
5. Do not modify `original/`.
6. One headless browser at a time; kill `msedge` before and after each run. A busy main
   thread makes every probe time out — that is a hang, not a measurement.

## Signal state
End every response with exactly one of:
`<STATUS>WORKING</STATUS>`
`<STATUS>DONE</STATUS>`      (Part A bar met, deliver/ exists, SMALL-MODEL.md has the table)
`<STATUS>BLOCKED</STATUS>`   (also write notes/BLOCKED.md)

Start by confirming in one short paragraph what the HANDOVER says the current failure is,
then continue working. Do not stop for approval.
"""

NEXT = r"""Continue from where you are. Do the next concrete step toward the passing bar.
Keep going until nothing is left. Append to notes/PROGRESS.md as you finish each milestone.
End with your STATUS line."""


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
        body = e.stdout or ""
        if isinstance(body, bytes):
            body = body.decode("utf-8", "replace")
        return f"{body}\n<STATUS>TIMEOUT</STATUS>", -1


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
            args, prompt, label = [], FIRST, "resume-initial"
        else:
            args, prompt, label = ["--continue"], NEXT, f"cont{r}"

        print(f"\n{'='*74}\nROUND {r} ({label})  已用 {spent/60:.0f}min\n{'='*74}", flush=True)
        txt, rc = call(args, prompt, ROUND_TIMEOUT)
        s = st(txt)
        log.append({"round": r, "rc": rc, "status": s, "chars": len(txt), "text": txt})
        (LOGDIR / f"rs-{r:02d}.md").write_text(
            f"# resume round {r} ({label})\nrc {rc} status {s} {len(txt)} chars\n\n---\n\n{txt}\n",
            encoding="utf-8")
        print(f"  rc={rc} status={s} chars={len(txt)}")
        print(txt[-2500:])
        if s in ("DONE", "BLOCKED"):
            print(f"\n>>> {s}"); break

    (LOGDIR / "resume-all.json").write_text(json.dumps(log, ensure_ascii=False, indent=1),
                                            encoding="utf-8")

    for n in ["PROGRESS.md", "SMALL-MODEL.md", "BLOCKED.md"]:
        p = Path(WORKDIR) / "notes" / n
        if p.exists():
            print(f"\n=== notes/{n}\n" + p.read_text(encoding="utf-8"))

    print(f"\n总耗时 {(time.time()-t0)/60:.1f} min, {len(log)} 轮")
    return 0


if __name__ == "__main__":
    sys.exit(main())
