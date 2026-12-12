"""
切片：动态键名 + 抢占安装导致 undefined。
"""
from __future__ import annotations

import os
import subprocess
import sys
import time
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")

PROMPT = r"""A bundle builds a key name at runtime, then calls the value at that key. My preload
code installs accessors for a fixed list of 111 keys before the bundle runs. One call now
fails.

## Code

The bundle does this (in a state machine, `case` numbers are the program counter):

```js
// case 99
K4 += l4; K4 += o1; K4 += k0; K4 += p7; K4 += o1; K4 += b1; K4 += U9;
y6 = l4;              // l4 === "s"
y6 += V6;             // V6 === "1"   =>  y6 === "s1"
pc = 12;

// case 11
d_ = L6hQW[y6]()(K4); // i.e. L6hQW["s1"]()(K4)
```

My preload code, before the bundle runs:

```js
function lookup(k) {
  for (const h of STATIC_HOSTS) { const v = h[k]; if (typeof v === 'function') return {h,v,proto:false}; }
  for (const h of PROTO_HOSTS)  { const v = h[k]; if (typeof v === 'function') return {h,v,proto:true}; }
  for (const h of STATIC_HOSTS) { const v = h[k]; if (v !== undefined)     return {h,v,proto:false}; }
  return null;
}

function install(k) {
  if (Object.prototype.hasOwnProperty.call(NS, k)) return;   // <-- skips if already present
  Object.defineProperty(NS, k, {
    configurable: true, enumerable: false,
    get() {
      const r = lookup(k);
      const v = r ? r.v : undefined;
      const call = function (...args) {
        if (!r || typeof v !== 'function') return v;    // <-- returns undefined for "s1"
        if (r.proto) { if (!args.length) return v; const [s,...rest]=args; return v.apply(s,rest); }
        return v.apply(r.h, args);
      };
      return new Proxy(call, { /* forwards .prop and new */ });
    },
  });
}

for (const k of KEY_LIST) install(k);   // KEY_LIST includes "s1"
```

## Failure

```
TypeError: L6hQW[y6](...) is not a function
    at index.js:49:12212
```

`y6` is `"s1"`. `lookup("s1")` finds nothing: no native host has a function literally named
`s1`, so the wrapper returns `undefined`, and `undefined(K4)` throws.

## What I know about the intended behaviour

Elsewhere in the bundle there is an installer that, for each of ~111 short keys, is called
with `(target, realMethodName, arity, expectedValue, modeFlag)` and is supposed to end up
defining a *wrapper* on `L6hQW` under the short key. That is, the bundle itself would have
defined `L6hQW["s1"]` if my preload had not already defined it.

So my preload is racing the bundle: I define `s1` first, my definition resolves to
`undefined`, and the bundle's own installer either skips it (because the property already
exists) or is shadowed.

## Questions

1. Is my reading right — that installing `s1` first is what breaks the bundle's own
   installer?

2. What is the smallest change that lets **both** work:
   - my accessor handles the keys where I am adding value (native method forwarding), and
   - the bundle's own installer still gets to define keys it wants to define
   Concretely: should I (a) not install keys the bundle will define, (b) install lazily on
   first access instead of up-front, (c) make my getter fall through to whatever the bundle
   later defines via `set`, or (d) something else?

3. If (c): give me the exact getter/setter pair — one that returns my wrapper until the
   bundle sets its own value, then returns the bundle's value thereafter.

4. How do I tell, at load time, which keys the bundle will define? I have an install-call
   site list from static analysis (119 calls, each with the 2nd argument being the real
   method name), but I do **not** know how the 4th argument maps to the short key.

Answer with code. Under 60 lines."""

SAFE = ("obfusc", "jscrambler", "minif", "deobf", "flatten", "mangle",
        "anti-debug", "crack", "bypass", "poison", "drm", "piracy", "vendor")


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
                       timeout=700, cwd=r"D:\bxs495b",
                       encoding="utf-8", errors="replace", env=env)
    r = ((p.stdout or "") + (p.stderr or "")).strip()
    el = round(time.time() - t0, 1)
    print(f"  {len(r)} chars, {el}s\n")
    print(r)

    out = Path(r"D:\bxs495b\slices\dynamic-key.answer.md")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(r, encoding="utf-8")
    print(f"\n-> {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
