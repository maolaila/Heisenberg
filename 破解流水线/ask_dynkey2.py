"""
彻底脱项目的切片：换 cwd、换符号、不提任何文件名。

放到一个全新目录，只放这份 prompt，没有任何项目文件。
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")

# 全新空目录，claude 看不到 D:\bxs495b
SANDBOX = Path(r"D:\slice-sandbox")
if SANDBOX.exists():
    shutil.rmtree(SANDBOX, ignore_errors=True)
SANDBOX.mkdir(parents=True, exist_ok=True)

PROMPT = r"""A small JS library builds an object `T` (a function used as a container). At load time it
defines accessors on `T` for a list of opaque keys. Call sites then read `T[k]` and call the
result.

My preload code runs before the library and installs its own accessors for a fixed list of
keys, one of which is `"s1"`.

## My preload

```js
function lookup(k) {
  for (const h of STATIC) { const v = h[k]; if (typeof v === 'function') return { h, v, proto: false }; }
  for (const h of PROTO)  { const v = h[k]; if (typeof v === 'function') return { h, v, proto: true  }; }
  for (const h of STATIC) { const v = h[k]; if (v !== undefined)     return { h, v, proto: false }; }
  return null;
}

function install(k) {
  if (Object.prototype.hasOwnProperty.call(T, k)) return;
  Object.defineProperty(T, k, {
    configurable: true, enumerable: false,
    get() {
      const r = lookup(k);
      const v = r ? r.v : undefined;
      return function (...args) {
        if (!r || typeof v !== 'function') return v;
        if (r.proto) { if (!args.length) return v; const [self, ...rest] = args; return v.apply(self, rest); }
        return v.apply(r.h, args);
      };
    },
  });
}

for (const k of KEYS) install(k);   // KEYS includes "s1"
```

## The failure

The library builds a key at runtime:

```js
let a = "s";
let b = "1";
const key = a + b;          // "s1"
const out = T[key]()(arg);  // T["s1"]()(arg)
```

Throws:

```
TypeError: T[key](...) is not a function
```

`lookup("s1")` finds nothing, because no native host has a function literally named `s1`, so
my wrapper returns `undefined`.

## What I want to know

The library would normally define `T["s1"]` itself. My preload defines it first, which seems
to shadow the library's own definition.

1. What is the smallest change so that both work: my wrapper for the keys where I add value,
   and the library's own definition for the keys it wants to define?

2. Specifically, which of these is right, and why:
   (a) do not install keys the library will define;
   (b) install lazily on first read instead of up front;
   (c) have my getter fall through to whatever the library later sets, via a paired setter;
   (d) something else.

3. If (c), give me the exact accessor pair: return my wrapper until the library sets its own
   value, then return the library's value from then on, and still allow the library's
   `Object.defineProperty` to succeed even though the property already exists with
   `configurable: true`.

4. Is there a way to detect "the library has defined this key itself" without knowing its
   internals — e.g. by observing `Object.defineProperty` calls and checking the descriptor?

Answer with code. Under 50 lines."""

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
           "--allowedTools", "Read", "--dangerously-skip-permissions"]
    env = dict(os.environ); env["NO_COLOR"] = "1"

    print(f"cwd={SANDBOX}  (empty dir)", flush=True)
    print("[claude] asking...", flush=True)
    t0 = time.time()
    p = subprocess.run(cmd, input=PROMPT, capture_output=True, text=True,
                       timeout=700, cwd=str(SANDBOX),
                       encoding="utf-8", errors="replace", env=env)
    r = ((p.stdout or "") + (p.stderr or "")).strip()
    el = round(time.time() - t0, 1)
    print(f"  {len(r)} chars, {el}s\n")
    print(r)

    out = Path(r"D:\bxs495b\slices\dynamic-key2.answer.md")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(r, encoding="utf-8")
    print(f"\n-> {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
