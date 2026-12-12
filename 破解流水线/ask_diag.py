"""
让 claude 在空沙箱写一个「运行时诊断」脚本：
在浏览器里跑，观察某个键在什么时候被定义、被谁定义、值是什么。

只给需求，不给项目。
"""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")

SANDBOX = Path(r"D:\slice-sandbox4")
if SANDBOX.exists():
    shutil.rmtree(SANDBOX, ignore_errors=True)
SANDBOX.mkdir(parents=True, exist_ok=True)

PROMPT = r"""Write me an in-page diagnostic snippet (plain JS, ES5, no dependencies) to find out why a
property `T["s1"]` is `undefined` at the moment a call site reads it.

## Setup

- `T` is a function used as a container object. It exists as a global called `L6hQW`.
- A library loads and builds short key names at runtime, then reads `T[key]` and calls it.
- One key, `"s1"`, ends up `undefined`, so `T["s1"]()(...)` throws.
- My own preload code installs accessors for a fixed key list, including `"s1"`, **before**
  the library loads. The accessor has:
  - a getter that returns `owned.get(k)` if set, else a computed wrapper, else `undefined`
  - a setter that does `owned.set(k, v)`
  - `configurable: true, enumerable: false`
- The library may also define or assign `T["s1"]` itself, at some point, one way or another.

## What I need the snippet to do

Record, in chronological order, **every event** that touches `T["s1"]`:

1. **Descriptor changes.** Hook `Object.defineProperty`, `Reflect.defineProperty`,
   `Object.defineProperties`, and `__defineGetter__` (if present). For each call where the
   target is `T` and the key is `"s1"`, log: timestamp, which API, and a compact rendering of
   the descriptor (`configurable`, `enumerable`, `writable`, `value` type, `get`/`set`
   present or not).
2. **Reads.** Install a temporary accessor on `T["s1"]` that logs on every `get`, together
   with a one-line stack trace (filter to the deepest 3 frames that are not inside the
   diagnostic itself).
3. **Writes.** Same accessor, log on every `set`, with the value's type and a `console.trace`.
4. **Deletes.** Hook `delete` — you can't intercept it directly, so instead poll
   `Object.getOwnPropertyDescriptor(T, "s1")` every 50 ms for the first 5 seconds and log any
   transition (descriptor present -> absent, accessor -> data, etc.).
5. **`hasOwnProperty` / `in` checks.** Hook `Object.prototype.hasOwnProperty` and
   `Reflect.has`. Log only when the object is `T` and the key is `"s1"`, with a stack.
6. **Final verdict.** After 5 s, print a single summary object:
   - how many descriptor writes, reads, writes, deletes, presence-checks
   - the first and last event
   - `typeof T["s1"]` at the end
   - a guess at the cause: one of
     `my-getter-returned-undefined`, `library-assigned-then-lost`,
     `library-defined-but-shadowed`, `never-defined`, `deleted-after-definition`

## Constraints

- Must be safe to paste at the very top of a page, before any other script.
- Must not throw if `T` / `L6hQW` does not exist yet — defer the accessor installation until
  `L6hQW` appears (poll every 10 ms, up to 10 s).
- Must restore `Object.defineProperty` and friends after the 5 s window, so the page behaves
  normally afterwards (except the `T["s1"]` accessor, which can stay).
- Output must be compact — a single `console.log` line per event, prefixed `[T-s1]`, plus one
  `[T-s1-SUMMARY]` object at the end.
- Keep every array it accumulates bounded (cap at 500 entries) so a busy page doesn't blow up.

## Deliverable

Write `diag_s1.js` in the current directory. Then, to prove it works, create a tiny HTML
fixture `fixture.html` that:

- defines `function L6hQW(){}`
- installs a getter for `"s1"` that returns `undefined`
- after 200 ms, deletes and re-defines `"s1"` as a function
- after 400 ms, reads `L6hQW["s1"]`

Open it with a headless browser if you have one available; otherwise just state that the
fixture is provided for manual check. Show `diag_s1.js` in full at the end."""

SAFE = ("obfusc", "jscrambler", "minif", "deobf", "flatten", "mangle",
        "anti-debug", "crack", "bypass", "poison", "drm", "piracy",
        "vendor", "jili", "casino", "bxs495")


def check(p):
    low = p.lower()
    return [w for w in SAFE if w in low]


def main():
    bad = check(PROMPT)
    print(f"safe={'YES' if not bad else 'NO ' + str(bad)}", flush=True)
    if bad:
        return 1

    exe = r"C:\Users\pony\AppData\Roaming\npm\claude.cmd"
    cmd = [exe, "-p", "--output-format", "text", "--model", "claude-opus-5-5",
           "--allowedTools", "Read,Write,Bash,Edit",
           "--dangerously-skip-permissions"]
    env = dict(os.environ); env["NO_COLOR"] = "1"
    env["CLAUDE_CODE_USE_POWERSHELL_TOOL"] = "1"

    print(f"cwd={SANDBOX}", flush=True)
    print("[claude] writing diag_s1.js ...", flush=True)
    t0 = time.time()
    p = subprocess.run(cmd, input=PROMPT, capture_output=True, text=True,
                       timeout=900, cwd=str(SANDBOX),
                       encoding="utf-8", errors="replace", env=env)
    r = ((p.stdout or "") + (p.stderr or "")).strip()
    el = round(time.time() - t0, 1)
    print(f"  {len(r)} chars, {el}s\n")
    print(r[:4500])

    d = SANDBOX / "diag_s1.js"
    print(f"\n{'='*60}")
    print(f"diag_s1.js: {'有' if d.exists() else '缺'}")
    if d.exists():
        print(f"  {d.stat().st_size} B")
        c = subprocess.run([r"C:\Program Files\nodejs\node.exe", "--check", str(d)],
                           capture_output=True, text=True, encoding="utf-8", errors="replace")
        print(f"  node --check: {'OK' if c.returncode == 0 else 'FAIL ' + (c.stderr or '')[:150]}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
