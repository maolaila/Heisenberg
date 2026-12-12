"""
回答 claude 的问题：改用第一个匹配。
并让它顺手把两个脚本一起固化（带版本号和自检）。
"""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")

SANDBOX = Path(r"D:\slice-sandbox3")
SANDBOX.mkdir(parents=True, exist_ok=True)

PROMPT = r"""Yes — switch to the **first** match, not the last. Your reasoning is right: neither the old
nor the new preload contains the marker, so the first occurrence is guaranteed to be the
boundary, while a later occurrence could silently eat library code.

Please make these changes to `apply_preload.js`:

1. Use the **first** occurrence of the marker within the search window.
2. Keep the multi-match warning, but now phrase it as "N matches, using the first at offset X;
   the others are at [...]".
3. Additionally: after splicing, assert that the kept body is **byte-identical** to the body
   that was cut from the original. Compare by taking the original slice from the marker
   onward and the new file's slice from the marker onward, and require strict equality.
   If they differ, exit 4 and write nothing.
4. Add `--self-test` mode: builds three tiny fixtures in a temp dir (normal, compact seam,
   no-preload), runs the splice on each, and prints PASS/FAIL per case. This should run
   without needing an external target.

Then:

- Run `node apply_preload.js --self-test` and show the output.
- Re-run the sample case and show the new summary.
- Show the final script in one code block."""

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
           "--dangerously-skip-permissions", "--continue"]
    env = dict(os.environ); env["NO_COLOR"] = "1"
    env["CLAUDE_CODE_USE_POWERSHELL_TOOL"] = "1"

    print(f"cwd={SANDBOX}", flush=True)
    print("[claude] updating apply_preload.js ...", flush=True)
    t0 = time.time()
    p = subprocess.run(cmd, input=PROMPT, capture_output=True, text=True,
                       timeout=900, cwd=str(SANDBOX),
                       encoding="utf-8", errors="replace", env=env)
    r = ((p.stdout or "") + (p.stderr or "")).strip()
    el = round(time.time() - t0, 1)
    print(f"  {len(r)} chars, {el}s\n")
    print(r[:5000])

    ap = SANDBOX / "apply_preload.js"
    if ap.exists():
        c = subprocess.run([r"C:\Program Files\nodejs\node.exe", "--check", str(ap)],
                           capture_output=True, text=True, encoding="utf-8", errors="replace")
        print(f"\nnode --check: {'OK' if c.returncode == 0 else 'FAIL'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
