"""精确找 syntax FAIL 的位置（逐字节二分）。

node 的报错是整行（文件只有 1 行），需要自己定位。
方法：用 acorn / esprima 不行（没装），改用 Node 的 VM 报错位置，
或者：从中间切断测试，二分找最小失败片段。
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")

TMP = Path(tempfile.gettempdir())


def check(code: str) -> tuple[bool, str]:
    f = TMP / "_diag.js"
    f.write_text(code, encoding="utf-8")
    r = subprocess.run(["node", "--check", str(f)], capture_output=True,
                       text=True, encoding="utf-8", errors="replace")
    return r.returncode == 0, (r.stderr or "")


def find_error_span(src: str) -> str:
    """用 V8 的详细报错（--stack-trace-limit）拿位置。"""
    # 用 vm 模块执行，能拿到 line/column
    js = f"""
const vm = require('vm');
const fs = require('fs');
const code = fs.readFileSync(process.argv[2], 'utf8');
try {{
  new vm.Script(code, {{ filename: 'x.js' }});
  console.log('OK');
}} catch (e) {{
  console.log('ERR:', e.message);
  const m = (e.stack || '').match(/x\\.js:(\\d+):(\\d+)/);
  if (m) console.log('POS:', m[1] + ':' + m[2]);
}}
"""
    (TMP / "_vm.js").write_text(js, encoding="utf-8")
    (TMP / "_in.js").write_text(src, encoding="utf-8")
    r = subprocess.run(["node", str(TMP / "_vm.js"), str(TMP / "_in.js")],
                       capture_output=True, text=True, encoding="utf-8",
                       errors="replace", timeout=180)
    return (r.stdout or r.stderr or "").strip()


def main() -> int:
    OUT = Path(r"D:\work-jobs\bxs\gamehub-deliver\0495_Boxing_King_Title_Match")
    d = json.loads((OUT / "manifest.json").read_text(encoding="utf-8"))

    # 用 pipeline_v3 的产物（虽然没写回，但可以重新生成）
    # 这里改用：直接读已写回的（pv3 没写回），所以重跑一遍逻辑
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from pipeline_v3 import process_file, BASE

    for f in d["files"]:
        if f.get("class") != "jscrambler" or f.get("action") != "replaced":
            continue
        obj = BASE / "objects" / f["original_sha256"][:2] / f["original_sha256"]
        if not obj.exists():
            continue
        print(f"\n{'='*72}\n{Path(f['path']).name}", flush=True)
        out, meta = process_file(obj, lambda s: None)
        if out is None:
            # 重新生成一次拿到内容
            from pipeline_v3 import (unescape_strings_only, flatten_all,
                                     parse_pools, find_state_vars,
                                     remove_pool_assignments, inline_positional,
                                     find_predicate_usage, neuter)
            raw = obj.read_text(encoding="utf-8", errors="replace")
            s1, _ = unescape_strings_only(raw)
            s2, _ = flatten_all(s1)
            pools = parse_pools(s2)
            protected = find_state_vars(s2)
            s3 = s2
            for nm in pools:
                pidx = {i for (n, i) in protected if n == nm}
                s3, _ = remove_pool_assignments(s3, nm, pidx)
            s4 = s3
            for nm, mp in pools.items():
                if not mp:
                    continue
                pidx = {i for (n, i) in protected if n == nm}
                s4, _, _ = inline_positional(s4, nm, mp, pidx)
            picks = find_predicate_usage(s4)
            likely = [p for p in picks if p["pred"] != "expr"]
            s5, _ = neuter(s4, likely)
            out = re.sub(r";{2,}", ";", s5)

        info = find_error_span(out)
        print(f"  {info[:300]}", flush=True)

        # 如果有 POS，打印上下文
        m = re.search(r"POS: (\d+):(\d+)", info)
        if m:
            line, col = int(m.group(1)), int(m.group(2))
            lines = out.split("\n")
            if line <= len(lines):
                txt = lines[line - 1]
                s = max(0, col - 200)
                print(f"\n  上下文（第{line}行 第{col}列）:", flush=True)
                print(f"  ...{txt[s:col + 150]!r}", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
