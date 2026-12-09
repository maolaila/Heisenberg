"""通用 RE 解码器 v2：同时支持单/双引号池。"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")

ANCHORS = ["window", "Proxy", "WeakMap", "WeakSet", "JSON", "Error", "NaN",
           "isFinite", "parseInt", "setTimeout", "atob", "decodeURIComponent",
           "performance", "Float32Array", "Uint8ClampedArray", "execArgv",
           "undefined", "function", "return", "prototype", "constructor",
           "Math", "Array", "Object", "String", "Number", "Boolean"]
SKIP = {"top", "bottom", "left", "right", "length", "apply", "call", "bind", "name"}


def unesc(s: str) -> str:
    def rep(m):
        try:
            return chr(int(m.group(1), 16))
        except ValueError:
            return m.group(0)
    s = re.sub(r"\\u([0-9a-fA-F]{4})", rep, s)
    s = re.sub(r"\\x([0-9a-fA-F]{2})", rep, s)
    return s


def find_pools(src: str) -> dict[str, dict]:
    """找所有 'NAME[N]=<str>' 的池（单/双引号都支持）。"""
    pools: dict[str, dict[int, str]] = {}
    pat = re.compile(r"""\b([A-Za-z_$][\w$]*)\[(\d+)\]\s*=\s*(['"])((?:\\.|(?!\3).)*)\3""")
    for m in pat.finditer(src):
        name, idx, q, val = m.group(1), int(m.group(2)), m.group(3), m.group(4)
        pools.setdefault(name, {})[idx] = val
    return {k: v for k, v in pools.items() if len(v) >= 5}


def decode_pool(src: str, name: str, pool: dict[int, str]) -> dict[int, str]:
    pat = re.compile(rf"\b{re.escape(name)}\[(\d+)\]\s*(=|\+=)\s*{re.escape(name)}\[(\d+)\]")
    chains, cur, srcs = {}, None, []
    for m in pat.finditer(src):
        dest, op, s = int(m.group(1)), m.group(2), int(m.group(3))
        if op == "=":
            if cur is not None and srcs:
                chains.setdefault(cur, srcs)
            cur, srcs = dest, [s]
        elif cur == dest:
            srcs.append(s)
        else:
            if cur is not None and srcs:
                chains.setdefault(cur, srcs)
            cur, srcs = dest, [s]
    if cur is not None and srcs:
        chains.setdefault(cur, srcs)
    out = {}
    for dest, ss in chains.items():
        parts = [pool[x] for x in ss if x in pool]
        if len(parts) == len(ss) and parts:
            v = "".join(parts)
            if v not in SKIP:
                out[dest] = v
    return out


def main() -> int:
    p = Path(sys.argv[1])
    raw = p.read_text(encoding="utf-8", errors="replace")
    src = unesc(raw)
    print(f"src {p.name} {len(raw):,} chars")

    pools = find_pools(src)
    print(f"pools: {[(k, len(v)) for k, v in pools.items()][:8]}")

    best = {}
    for name, pool in pools.items():
        d = decode_pool(src, name, pool)
        if len(d) > len(best):
            best = d
            print(f"  {name}: {len(pool)} items -> {len(d)} decoded")

    print(f"\ntotal {len(best)} decoded")
    for k in sorted(best)[:20]:
        print(f"  [{k}] {best[k]!r}")

    anchors = [a for a in ANCHORS if any(a in v for v in best.values())]
    print(f"\nanchors {len(anchors)}/{len(ANCHORS)}: {anchors[:10]}")
    print("PASS" if len(anchors) >= 5 else "FAIL")

    out = Path("re_out")
    out.mkdir(exist_ok=True)
    (out / f"{p.stem}_strings.json").write_text(
        json.dumps({str(k): v for k, v in sorted(best.items())}, ensure_ascii=False, indent=1),
        encoding="utf-8")
    return 0 if len(anchors) >= 5 else 1


if __name__ == "__main__":
    sys.exit(main())
