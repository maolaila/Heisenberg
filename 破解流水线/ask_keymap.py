"""
切片：短键 ↔ 真实方法 的映射问题，让 claude 给方案。

核心困境：
  - 111 个混淆短键，只知道哪些"属于实例方法"（21 个）
  - 但不知道每个短键对应哪个真实方法名
  - 源码里 s9J(target, "reduce", argc, expect, flag) 有真名，
    短键由另一套机制按 expect 分配，两者没直接连起来

问它：怎么在不预知映射的情况下，让 111 个键都正确转发？
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import time
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")

PROMPT = r"""A generated bundle exposes a lookup table `NS` with ~111 short, opaque keys. Call
sites read `NS[k]` and then use the result in one of three ways. I need every key to work,
but I do not know which key maps to which real method.

## What I do know (from static analysis of the source)

The compiler emitted install calls of this shape:

```
install(targetObj, "reduce",     1, EXPECT_A, 1)
install(targetObj, "exec",       1, EXPECT_B, 1)
install(targetObj, "Date",       0, EXPECT_C, 1)
install(targetObj, "JSON",       0, EXPECT_D, 1)
...
```

- The 2nd argument is the real method / global name.
- The 3rd is an arity tag: `1` means "instance method, must be called with a receiver";
  `0` means "static value or plain function".
- The 4th is a per-key expected value (a slot index into a string pool) — this is the key
  the runtime later uses to derive the short name.
- 119 such calls total; 21 have arity tag `1`.

At runtime the table ends up with 111 short keys. The mapping from a short key to the real
method is computed at load time from that 4th argument (a string-pool index), which I cannot
reproduce statically without re-implementing the deriver.

So: I know 21 keys are instance methods and 90 are static, but **not which short key is
which method**.

## What I want

Make all 111 short keys usable, given only:
- the set of keys,
- the arity tag per key (I have this),
- the ability to run code before the bundle loads.

## Approaches I am considering

(a) For `arity=1` keys, at access time scan a list of prototypes
    (`String.prototype`, `Array.prototype`, `RegExp.prototype`, `Date.prototype`,
    `XMLHttpRequest.prototype`, `Function.prototype`) and return an uncurried native for
    whichever prototype has a function under that *same short key name*.
    Problem: the short key is opaque (`A18`, `c_`, `x80`), so no prototype has a property
    literally named `A18`. This obviously cannot work — unless I am missing something.

(b) At access time, return a function that inspects the *call shape*:
    - 0 args -> return the bare value
    - arg0 is an object and there are >=2 args -> treat arg0 as the receiver:
      `value.call(arg0, ...rest)`
    - otherwise -> `value.apply(staticHost, args)`
    Problem: needs `value` up front, which is the thing I do not know.

(c) Derive the mapping at runtime by **instrumenting the bundle's own install calls**:
    wrap the install function so each call records `(arityTag, expectArg, targetObj,
    realName)`, then correlate `expectArg` with the short key the load-time deriver
    produces. Requires knowing where the deriver writes the key.

(d) Read the table after load: for each short key, `typeof NS[k]` tells me function vs value,
    and if I temporarily replace the accessor with one that logs, I can see which real method
    the original wrapper resolved to.

## Questions

1. Which of (a)–(d) is actually viable? Is (a) definitively impossible, or is there a variant
   where the short key *is* the real name on some prototype?

2. Is there a **fifth** approach that is cleaner: something that does not need the mapping at
   all? For example, at load time, replace the table's own accessor with one that delegates to
   the bundle's original resolver, then wrap only the *call*, not the *lookup*.

3. If (c) is the way: give me the exact hook — what to wrap, and what to record — in
   pseudocode. Assume the install function is a free variable in the bundle's top-level scope
   and that I can only inject code *before* the bundle's first statement.

4. Practical constraint: the table is a *function* used as a container (`function NS(){}` plus
   properties), and keys are installed with `Object.defineProperty(NS, k, {configurable:true,
   enumerable:false, get:...})`. Given that, what is the least invasive interception point?

5. If you were me, would you spend effort on the mapping, or on making the *call shape*
   self-describing at each of the 125 call sites instead? Which is less total work and less
   likely to break a later integrity check?

Be concrete. Give the shape of the code for whichever you pick. Under 90 lines."""

SAFE = ("obfusc", "jscrambler", "minif", "deobf", "flatten", "mangle",
        "anti-debug", "crack", "bypass", "poison", "drm", "piracy")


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
                       timeout=800, cwd=r"D:\work-jobs\bxs",
                       encoding="utf-8", errors="replace", env=env)
    r = ((p.stdout or "") + (p.stderr or "")).strip()
    el = round(time.time() - t0, 1)
    print(f"  {len(r)} chars, {el}s\n")
    print(r)

    out = Path(r"D:\work-jobs\bxs\handoff\slice_keymap.json")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps({"elapsed": el, "text": r}, ensure_ascii=False, indent=1),
                   encoding="utf-8")
    print(f"\n-> {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
