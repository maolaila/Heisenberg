"""
第二个切片：只问一个具体调用点为什么崩。

不涉及全局视野，就是"这段代码为什么报 object is not a function"。
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import time
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")

PROMPT = r"""A generated bundle has a lookup layer that returns wrappers. One call fails and I want to
know exactly why, and the smallest fix.

## The wrapper (host-style)

```js
Object.defineProperty(NS, k, {
  get() {
    const h = hostOf(k);                 // scans window / String / Array / Object / ...
    const m = h ? h[k] : undefined;      // e.g. for "reduce": h === Array.prototype
    return function () {
      if (typeof m !== 'function') return m;
      if (arguments.length === 0) return m;
      return m.apply(h, arguments);      // thus: Array.prototype.reduce.apply(Array.prototype, args)
    };
  }
});
```

`hostOf` returns, in order, the first of these that owns `k` as a function:

```js
[window, String, Array, Number, Boolean, Object, Math, JSON, Date, Function, RegExp,
 Reflect, Proxy, Symbol, Map, Set, WeakMap, WeakSet, Promise, Error, ArrayBuffer,
 DataView, Uint8Array,
 String.prototype, Array.prototype, Number.prototype, Object.prototype,
 Function.prototype, RegExp.prototype, Date.prototype]
```

## The failure

```
TypeError: object is not a function
    at Array.reduce (<anonymous>)
```

Thrown on the very first call site that touches it. `NS.reduce` is read, then called with
what looks like `(thisArg, fn, init)` — three arguments.

## What I assume is happening

`hostOf("reduce")` finds `Array.prototype` (several candidates before it do not own
`reduce`... though `window` might, if something put a global `reduce` there). So the
wrapper calls `Array.prototype.reduce.apply(Array.prototype, [thisArg, fn, init])`.
Inside, `Array.prototype.reduce` treats its receiver (`Array.prototype`) as the array; its
first argument (`thisArg`) is used as the callback; `thisArg` is an object, hence
"object is not a function".

## Questions

1. Is that reading correct? If not, what else produces `object is not a function` from
   `Array.reduce`?

2. Given the *same* wrapper shape must stay for the other ~110 keys, what is the smallest
   change that makes this specific key work? I do not want to rewrite the whole bridge.

3. Two candidates I have in mind — tell me which is right and why:
   (a) if `arguments.length >= 2` and `typeof arguments[1] === 'function'`, treat
       `arguments[0]` as the receiver: `return m.call(arguments[0], arguments[1], arguments[2])`;
   (b) detect "this key is an instance method" by probing
       `typeof m.call([], ...) === ...` at bridge build time, and mark it.
   Is there a (c) that is simpler and more robust?

4. If the bundle later compares `Function.prototype.toString` of what it looked up, would
   either (a) or (b) change the value returned by `NS.reduce.toString`? I care because the
   wrapper is what gets handed out, not the native.

Answer with code, under 50 lines."""

SAFE = ("obfusc", "jscrambler", "minif", "deobf", "flatten", "mangle",
        "anti-debug", "crack", "bypass", "poison", "drm", "piracy")
CJK = None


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
           "--allowedTools", "Read", "--dangerously-skip-permissions"]
    env = dict(os.environ); env["NO_COLOR"] = "1"

    print("\n[claude] asking...", flush=True)
    t0 = time.time()
    p = subprocess.run(cmd, input=PROMPT, capture_output=True, text=True,
                       timeout=700, cwd=r"D:\work-jobs\bxs",
                       encoding="utf-8", errors="replace", env=env)
    r = ((p.stdout or "") + (p.stderr or "")).strip()
    el = round(time.time() - t0, 1)
    print(f"  {len(r)} chars, {el}s\n")
    print(r)

    out = Path(r"D:\work-jobs\bxs\handoff\slice_reduce.json")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps({"elapsed": el, "text": r}, ensure_ascii=False, indent=1),
                   encoding="utf-8")
    print(f"\n-> {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
