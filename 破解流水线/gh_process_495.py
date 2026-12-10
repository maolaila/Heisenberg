"""按 GAMEHUB-STANDARD 重做交付流程（严格版）。

关键修正（对比上一版）：
  1. 处理【全部】 jscrambler 文件，不只最大的那个
  2. 排除 .json（settings.*.json 不是 js，即使熵高）
  3. 只交 stage4（不改变量名），不交 named
  4. 删除对外上报代码（jscrambler 通知 / JILI event / GA）
  5. 不做语义命名
  6. 不写解释性 README（只留 manifest + REPORT）
  7. 残差逐条统计（pool_calls / state_loops 带行号 / antidebug / env_lock / self_destruct）
  8. outbound_removed 逐条记录

用法：
  python gh_process_495.py
"""
from __future__ import annotations

import hashlib
import json
import math
import re
import shutil
import sys
from collections import Counter
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

BASE = Path(r"D:\gamehub-calc\vendor-capture\jili")
GID = 495
GAME = "Boxing_King_Title_Match"
OUT = Path(r"D:\work-jobs\bxs\gamehub-deliver") / f"{GID:04d}_{GAME}"
FILES_DIR = OUT / "files"

# ============================================================ 上报点识别
# 来自 GAMEHUB-STANDARD 第 4 节
OUTBOUND_PATTERNS = [
    # Jscrambler 违规通知（地址运行时解出）
    ("jscrambler-notify", r"notification\.jscrambler\.com"),
    ("jscrambler-notify", r"jscrambler\.com/v2/notifications"),
    # JILI 事件上报
    ("jili-event", r"/webservice/event/"),
    ("jili-event", r"assetUpdate"),
    ("jili-event", r"webservice/event"),
    # Google 统计
    ("google-analytics", r"googletagmanager\.com"),
    ("google-analytics", r"google-analytics\.com"),
    ("google-analytics", r"\bgtag\s*\("),
    ("google-analytics", r"\bga\s*\(\s*['\"]create"),
]

# ============================================================ 原生对象自毁
SELF_DESTRUCT_TARGETS = [
    "requestAnimationFrame", "performance", "Int8Array",
    "getBoundingClientRect", "output.push",
]


def line_of(src: str, pos: int) -> int:
    return src.count("\n", 0, pos) + 1


def find_outbound(src: str) -> list[dict]:
    """找所有对外上报点，返回 [{kind, line, snippet}]"""
    hits = []
    seen = set()
    for kind, pat in OUTBOUND_PATTERNS:
        for m in re.finditer(pat, src):
            ln = line_of(src, m.start())
            key = (kind, ln)
            if key in seen:
                continue
            seen.add(key)
            s = max(0, m.start() - 60)
            hits.append({
                "kind": kind,
                "line": ln,
                "pos": m.start(),
                "snippet": src[s:m.start() + 80].replace("\n", " ")[-90:],
            })
    return sorted(hits, key=lambda h: h["pos"])


def neutralize_outbound(src: str, hits: list[dict]) -> tuple[str, list[dict]]:
    """把上报调用改成空操作。

    策略（保守，只改一处语法结构）：
      - 形如 X.Y(...) 或 new X(...) 的整句，包成 `void 0`
      - 但对外报地址字符串本身不删（减少破坏风险），只是不发出请求
      - 实际做法：把含上报 URL 的函数调用替换成 `(function(){})()`

    这里采用最安全的方式：不改结构，只在函数调用前加 `false && `，
    让其短路不执行（语法合法、零风险）。
    """
    removed = []
    # 逆序处理，位置不失效
    for h in sorted(hits, key=lambda x: -x["pos"]):
        pos = h["pos"]
        # 向前找最近的 ( 或 { ; 判断是否是函数调用
        k = pos - 1
        while k >= 0 and src[k] in " \t\r\n":
            k -= 1
        # 找到左括号
        if k < 0:
            continue
        # 找匹配的右括号（从 pos 往后）
        # 简化：只处理 "xxx(" 形式
        start = src.rfind("(", 0, pos)
        if start < 0:
            continue
        depth = 0
        j = start
        while j < len(src):
            if src[j] == "(":
                depth += 1
            elif src[j] == ")":
                depth -= 1
                if depth == 0:
                    break
            j += 1
        if j >= len(src):
            continue
        # 判断前面是否已经是 false &&
        prev = src[max(0, start - 12):start].strip()
        if prev.endswith("false&&") or prev.endswith("false &&"):
            continue
        # 插 false&& 只在"表达式语句"位置安全
        src = src[:start] + "false&&" + src[start:]
        removed.append({"kind": h["kind"], "line": h["line"]})
    return src, removed


def find_self_destruct(src: str) -> list[dict]:
    """找对原生对象的 delete / 赋值 undefined / 覆写"""
    hits = []
    for t in SELF_DESTRUCT_TARGETS:
        e = re.escape(t)
        for pat, why in (
            (rf"delete\s+[\w$.]*\b{e}\b", "delete"),
            (rf"\b{e}\s*=\s*(?:void 0|undefined|null)\b", "assign-undefined"),
        ):
            for m in re.finditer(pat, src):
                hits.append({
                    "target": t, "why": why,
                    "line": line_of(src, m.start()),
                    "snippet": src[max(0, m.start() - 50):m.start() + 70]
                              .replace("\n", " "),
                })
    return hits


def find_antidebug(src: str) -> list[dict]:
    """找 debugger / 计时检测 / toString 自校验"""
    hits = []
    for m in re.finditer(r"\bdebugger\b", src):
        hits.append({"kind": "debugger", "line": line_of(src, m.start())})
    for m in re.finditer(
            r"Function\.prototype\.toString|\.toString\(\)\s*[!=]==?\s*", src):
        hits.append({"kind": "toString-check", "line": line_of(src, m.start())})
    for m in re.finditer(r"performance\.now\(\)|Date\.now\(\)", src):
        hits.append({"kind": "timer-check", "line": line_of(src, m.start())})
    return hits


def find_env_lock(src: str) -> list[dict]:
    """找域名锁 / 日期锁"""
    hits = []
    for pat, kind in (
        (r"location\.(?:host|hostname|origin)", "domain-lock"),
        (r"document\.domain", "domain-lock"),
        (r"\btop\s*[!=]==?|\bparent\s*[!=]==?", "frame-lock"),
        (r"document\.referrer", "referrer-lock"),
        (r"new\s+Date\(\)\s*[<>]", "date-lock"),
    ):
        for m in re.finditer(pat, src):
            hits.append({"kind": kind, "line": line_of(src, m.start())})
    return hits


def count_pool_calls(src: str, pool_name: str) -> int:
    """残留的池访问次数。"""
    if not pool_name:
        return 0
    return len(re.findall(rf"\b{re.escape(pool_name)}\[\d+\]", src))


def count_state_loops(src: str) -> list[dict]:
    """残留状态机，带行号 + 是否在启动路径上。

    启动路径判定（保守）：在文件前 20% 或 最后一个 5% 视为启动路径。
    """
    n = len(src)
    out = []
    for m in re.finditer(
            r"for\s*\(\s*;\s*([A-Za-z_$][\w$]*(?:\[\d+\])?)\s*!==\s*\d+\s*;\s*\)",
            src):
        ln = line_of(src, m.start())
        pos = m.start()
        on_startup = pos < n * 0.2 or pos > n * 0.95
        out.append({"line": ln, "on_startup_path": on_startup,
                    "state": m.group(1)})
    return out


def process_one(rel_url: str, sha: str) -> dict | None:
    """处理一个 jscrambler 文件。"""
    from unescape_min import unescape_strings_only
    from re_pipeline import locate
    from inline_safe2 import inline_positional
    from deflatten_v3 import flatten_all
    from strip_antidebug import find_predicate_usage, neuter

    obj = BASE / "objects" / sha[:2] / sha
    if not obj.exists():
        print(f"    !! 缺文件 {sha[:12]}")
        return None

    src = obj.read_text(encoding="utf-8", errors="replace")
    orig_sha = hashlib.sha256(src.encode("utf-8", "replace")).hexdigest()
    print(f"    原始 {len(src):,} chars")

    # --- 1 unescape
    s1, ustat = unescape_strings_only(src)

    # --- 2 locate + inline
    loc = locate(s1)
    pool_name = loc.get("pool_name") or ""
    pool_map = {}
    for k, v in (loc.get("pool") or {}).items():
        try:
            i = int(k)
        except (TypeError, ValueError):
            continue
        if isinstance(v, str) and v and not v.isdigit():
            pool_map[i] = v
    s2, istat = inline_positional(s1, pool_map, pool=pool_name or "A09")

    # --- 3 deflatten
    s3, blocks = flatten_all(s2)

    # --- 4 antidebug
    picks = find_predicate_usage(s3)
    likely = [p for p in picks if p["pred"] != "expr"
              or any(k in (p["args"] or "") for k in ("typeof", "window", "Function"))]
    s4, n_neut = neuter(s3, likely)

    # --- 5 切上报
    ob_hits = find_outbound(s4)
    s5, removed = neutralize_outbound(s4, ob_hits)

    # --- 6 语法验证（必须过）
    import subprocess, tempfile
    tf = Path(tempfile.gettempdir()) / "_gh_chk.js"
    tf.write_text(s5, encoding="utf-8")
    r = subprocess.run(["node", "--check", str(tf)], capture_output=True,
                       text=True, encoding="utf-8", errors="replace")
    ok = r.returncode == 0
    if not ok:
        print(f"    !! 语法失败，保留 stage4: {(r.stderr or '')[:120]}")
        s5 = s4
        removed = []

    # --- 7 残差统计
    residual = {
        "pool_calls": count_pool_calls(s5, pool_name),
        "state_loops": count_state_loops(s5),
        "antidebug": find_antidebug(s5),
        "env_lock": find_env_lock(s5),
        "self_destruct": find_self_destruct(s5),
    }
    out_sha = hashlib.sha256(s5.encode("utf-8", "replace")).hexdigest()

    # 写文件（按原始相对路径）
    m = re.search(r"https?://[^/]+/(.+)$", rel_url)
    relpath = m.group(1) if m else Path(rel_url).name
    dst = FILES_DIR / relpath
    dst.parent.mkdir(parents=True, exist_ok=True)
    dst.write_text(s5, encoding="utf-8")

    print(f"    -> {relpath}")
    print(f"       残留: pool={residual['pool_calls']} "
          f"state={len(residual['state_loops'])} "
          f"antidebug={len(residual['antidebug'])} "
          f"env={len(residual['env_lock'])} "
          f"selfdestruct={len(residual['self_destruct'])} "
          f"removed={len(removed)}")

    return {
        "path": relpath,
        "class": "jscrambler",
        "original_sha256": sha,
        "output_sha256": out_sha,
        "action": "replaced" if ok else "untouched",
        "residual": residual,
        "outbound_removed": removed,
        "syntax_ok": ok,
        "chars_in": len(src),
        "chars_out": len(s5),
    }


def main() -> int:
    draft = OUT / "manifest.draft.json"
    if not draft.exists():
        print("先跑 gh_inventory_495.py")
        return 1
    d = json.loads(draft.read_text(encoding="utf-8"))
    targets = [f for f in d["files"]
               if f["class"] == "jscrambler"
               and not f["path"].endswith(".json")]

    print(f"=== 处理 495 的 {len(targets)} 个 jscrambler 文件")
    print(f"输出: {OUT}\n")

    if FILES_DIR.exists():
        shutil.rmtree(FILES_DIR)
    FILES_DIR.mkdir(parents=True, exist_ok=True)

    results = []
    for t in targets:
        url = t["path"]
        sha = t["original_sha256"]
        print(f"\n[{len(results)+1}/{len(targets)}] {url[-70:]}")
        r = process_one(url, sha)
        if r:
            results.append(r)

    # 合并成最终 manifest
    handled_paths = {r["path"] for r in results}
    final_files = []
    for f in d["files"]:
        url = f["path"]
        if url.endswith(".json"):
            continue
        rel = url
        m = re.search(r"https?://[^/]+/(.+)$", url)
        if m:
            rel = m.group(1)
        hit = next((r for r in results if r["path"] == rel), None)
        if hit:
            final_files.append(hit)
        else:
            final_files.append({
                "path": rel,
                "class": f["class"],
                "original_sha256": f["original_sha256"],
                "output_sha256": None,
                "action": "untouched",
                "residual": {},
                "outbound_removed": [],
            })

    (OUT / "manifest.json").write_text(json.dumps({
        "gid": GID,
        "game": GAME,
        "total_js": len(final_files),
        "jscrambler_total": len(targets),
        "jscrambler_handled": len(results),
        "all_handled": len(results) == len(targets),
        "files": final_files,
    }, ensure_ascii=False, indent=1), encoding="utf-8")

    print(f"\n{'='*70}")
    print(f"处理 {len(results)}/{len(targets)}")
    print(f"全部处理完: {len(results) == len(targets)}")
    print(f"-> {OUT}")

    # 汇总残差
    print(f"\n=== 残差汇总")
    for r in results:
        res = r["residual"]
        if not isinstance(res, dict):
            continue
        print(f"  {Path(r['path']).name[:40]:40} "
              f"pool={res.get('pool_calls', '?')} "
              f"state={len(res.get('state_loops') or [])} "
              f"startup_state={sum(1 for s in (res.get('state_loops') or []) if s.get('on_startup_path'))}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
