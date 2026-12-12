"""
run_long2.py: 完整任务（含本地小模型调优），一次交给 claude 跑到 DONE。

新增第 9 节：本地小模型
  - 环境已就位（llama-server + Qwen4-35B-A3B-abliterated Q3_K_XL）
  - 任务：把它调成能承担「判定手法类型 / 补漏 / 给命名」这个角色
  - 必须用本任务的真实样本，不许编
  - 要有可量化的评测（不是"感觉好多了"）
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

TASK = r"""You are working inside D:\bxs495b on one self-contained job. You will be resumed
in the same session until you declare it finished, so take as many internal steps as you need.

## Read first
`notes/AUTH.md` (scope and authorization), then `notes/README.md`, `FACTS.md`, `ISSUE.md`,
`CHECKLIST.md`, `HOWTO.md`.

## Part A — the build

Take this build from "does not finish starting up" to a fully passing, packaged, evidenced
deliverable. Decide details yourself. Fix the tooling when it blocks you.

Hard constraints:
1. Everything stays inside D:\bxs495b. No absolute paths to outside caches.
2. Every script must run here. `@babel/*` is NOT vendored — prefer babel-free rewrites
   (Node's `vm` can parse-check a wrapped script). Vendor only if truly necessary.
3. Never claim something works without a measurement. If you cannot measure it, write
   `open` and name the missing evidence.
4. Append one line to `notes/PROGRESS.md` after each milestone:
   `<ISO time> | <milestone> | <number or verdict> | <evidence file>`
5. Do not modify `original/`.

Passing bar for Part A:
- reaches its first interactive state (canvas drawing, engine scene live, main loop running)
- zero runtime exceptions
- built-ins intact (Object/Array/push/setTimeout/String/JSON) throughout
- outbound request count 0 with blocking disabled, verified under a non-localhost hostname
- built-in fingerprint identical at 0 / 1 / 5 / 10 minutes
- a 10-minute soak completes with the scene still live
- a packaged `deliver/` with manifest + per-file sha256 + script-generated REPORT.md

Where things stand:
- `build/` hangs: the startup loop is still present in that copy.
- `out/r2/` (startup loop emptied + the `h1[j8]` accessor fixed) no longer hangs but throws
  at `index.83574.js:3122:58`: `_.apply is not a function`, inside the `L6hQW.r8k`
  accessor — the same stale-stub problem in a different accessor family. Extending
  "cache only real producer output" to the `L6hQW.<slot>` accessors is the obvious next step.
- A downstream `t.output.push is not a function` in the cocos bundle usually means a
  built-in got replaced; expect it to clear once that accessor family is fixed.

Practical notes:
- One headless browser at a time. Kill `msedge` before and after each run.
- A busy main thread makes every probe time out; that is a hang, not a measurement.
- `render3.js <tree> <port> <cdpPort> <label> [waitSec]`; tree is `original`, `build`, `out/rX`.
- The app requests `aeond/...` while the capture stores `aeon/...`; same-name mirroring
  handles it. `app/...` vs `bkex/...` likewise.

## Part B — the local small model

A local model runs on this machine and is meant to handle the narrowly-scoped judgement
work: classify which technique a fragment uses, suggest the concrete fix, and name things.
It must not be asked to do general reasoning.

Environment that already exists on this machine (verify before relying on it):
- `llama-server.exe` is running (a llama.cpp server).
- Model files under `D:\models\llm\qwen4-35b-a3b-abliterated\` (two GGUF shards,
  `UD-Q3_K_XL`, ~28.8 GB total).
- Discover the server's listening port and confirm the chat endpoint responds.
  If it is not running, start it yourself from the GGUF files and record the exact command.

Your job for Part B:

1. **Define the two or three narrow tasks** the small model should own. Derive them from
   the real work in this folder, e.g.:
   - given a code fragment, say which technique family it belongs to (classify)
   - given a failing slot access, propose the concrete edit (repair)
   - given an identifier, propose a readable name consistent with neighbours (naming)
2. **Build a measured eval set from real samples**, not invented ones. Pull at least 30
   real fragments out of `original/` and `build/`, label them, and store the labels as
   JSON. Every sample must cite the byte range it came from.
3. **Evaluate the model on that set** and record the score: exact-match accuracy for
   classification and naming, and "edit accepted by the validator" rate for repair.
   Report the baseline with the model's default settings first.
4. **Tune it** and re-evaluate after each change. Tuning levers you may use:
   prompt/format, temperature, stop strings, few-shot examples taken from the eval set,
   a GBNF grammar to constrain output shape, and batch/slice size. Record every setting
   you tried and its score. Keep a table in `notes/SMALL-MODEL.md`.
5. **Pick the best configuration** by measured score, and write it into a small runner
   script inside `tools/` that takes a fragment and returns the structured answer.
6. State plainly which of the three tasks the model is good enough for, and which still
   need the deterministic code path. Do not overstate.

Rules for Part B:
- Latency matters: record median latency per call and keep it usable (aim well under 10 s
  per judgement at the chosen batch size).
- Do not train or fine-tune weights unless you can show a measured gain over prompting;
  if you do, record the exact data and command.
- If the model cannot reach a usable score on a task, say so and fall back to rules for it.
- `notes/SMALL-MODEL.md` must contain: task definitions, eval-set description, the
  settings→score table, the chosen config, and the latency numbers.

## Final deliverable
```
deliver/
  manifest.json      per-file sha256 + size
  files/             the passing output, same relative paths
  harness/           mock backend, or a note pointing at render3.js
  evidence/          all JSON/text evidence
  REPORT.md          item-by-item vs CHECKLIST, each with pass/fail + evidence file
notes/SMALL-MODEL.md the evaluation and tuning record
tools/               including the small-model runner
```
`REPORT.md` generated by a script, not hand-written.

## How to signal state
End every response with exactly one of:
`<STATUS>WORKING</STATUS>`
`<STATUS>DONE</STATUS>`      (only when Part A's bar is met AND deliver/ exists AND
                              notes/SMALL-MODEL.md has the measured table)
`<STATUS>BLOCKED</STATUS>`   (also write notes/BLOCKED.md)
"""


def call(args: list[str], prompt: str, timeout: int) -> tuple[str, int]:
    exe = r"C:\Users\pony\AppData\Roaming\npm\claude.cmd"
    cmd = [exe, "-p", "--output-format", "text", "--model", "claude-opus-5-5",
           "--allowedTools", "Read,Glob,Grep,Bash,Edit,Write",
           "--disallowedTools", "WebFetch,WebSearch,Task,Agent",
           "--add-dir", WORKDIR,
           "--dangerously-skip-permissions"] + args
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


def status_of(t: str) -> str:
    m = re.search(r"<STATUS>(\w+)</STATUS>", t)
    return m.group(1) if m else "NONE"


def main() -> int:
    t0 = time.time()
    log = []
    for r in range(1, MAX_ROUNDS + 1):
        spent = time.time() - t0
        if spent > TOTAL_BUDGET:
            print(f"总预算用尽 {spent/3600:.1f}h")
            break

        if r == 1:
            args, prompt, label = [], TASK, "initial"
        else:
            args = ["--continue"]
            prompt = ("Continue from where you are. Do the next concrete step. "
                      "Keep going until nothing is left. End with your STATUS line.")
            label = f"cont{r}"

        print(f"\n{'='*74}\nROUND {r} ({label})  已用 {spent/60:.0f}min\n{'='*74}", flush=True)
        txt, rc = call(args, prompt, ROUND_TIMEOUT)
        st = status_of(txt)
        log.append({"round": r, "rc": rc, "status": st, "chars": len(txt), "text": txt})
        (LOGDIR / f"l2-{r:02d}.md").write_text(
            f"# round {r} ({label})\nrc {rc} status {st} {len(txt)} chars\n\n---\n\n{txt}\n",
            encoding="utf-8")
        print(f"  rc={rc} status={st} chars={len(txt)}")
        print(txt[-2500:])
        if st in ("DONE", "BLOCKED"):
            print(f"\n>>> {st}")
            break

    (LOGDIR / "l2-all.json").write_text(json.dumps(log, ensure_ascii=False, indent=1),
                                        encoding="utf-8")

    for name in ["PROGRESS.md", "SMALL-MODEL.md", "BLOCKED.md"]:
        p = Path(WORKDIR) / "notes" / name
        if p.exists():
            print(f"\n=== notes/{name}\n" + p.read_text(encoding="utf-8"))

    print(f"\n总耗时 {(time.time()-t0)/60:.1f} min, {len(log)} 轮")
    return 0


if __name__ == "__main__":
    sys.exit(main())
