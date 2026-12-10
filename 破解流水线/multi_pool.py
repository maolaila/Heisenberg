"""多池处理：一个文件里可能有多个 `[arguments]` 池，必须全部处理。

实测 495：
  index.83574.js: p4(969) m6J(291) g9u(60) B47(33) ...  多个池
  index.1be1b.js: G3S(1004) k96(560) o4B(444) d4L(356) ...  至少 5 个
只处理 locate() 返回的那一个 -> 残留 150-376 次。

修法：
  1. 找出文件里【所有】 `X=[arguments]` 声明
  2. 对每个池分别：解析种子 + 展开链 + 内联
  3. 循环直到没有可处理的池（或达到上限）
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")


def find_all_pools(src: str) -> list[str]:
    """找出所有池变量名。"""
    names = []
    for m in re.finditer(r"([A-Za-z_$][\w$]{0,20})\s*=\s*\[arguments\]", src):
        n = m.group(1)
        if n not in names:
            names.append(n)
    return names


def pool_ref_count(src: str, pool: str) -> int:
    return len(re.findall(rf"\b{re.escape(pool)}\[\d+\]", src))


def process_all_pools(src: str, log=None) -> tuple[str, list[dict]]:
    """对所有池做 locate + inline，循环直到收敛。

    返回 (新源码, 每个池的处理报告)
    """
    from re_pipeline import locate
    from inline_safe2 import inline_positional

    reports = []
    cur = src
    seen = set()

    for round_i in range(12):          # 最多 12 轮（池可能嵌套）
        pools = find_all_pools(cur)
        todo = [(p, pool_ref_count(cur, p)) for p in pools]
        todo = [(p, c) for p, c in todo if c > 0 and p not in seen]
        todo.sort(key=lambda x: -x[1])   # 先处理大的

        if not todo:
            break

        progressed = False
        for pname, cnt in todo:
            seen.add(pname)
            # 用 locate 但强制指定池名
            try:
                loc = locate(cur)
                # 如果 locate 选的不是这个池，手动构造
                if (loc.get("pool_name") or "") != pname:
                    from locate_v2 import build_pool_fixpoint, parse_assignments
                    pool_map = build_pool_fixpoint(cur, pname)
                else:
                    pool_map = {}
                    for k, v in (loc.get("pool") or {}).items():
                        try:
                            i = int(k)
                        except (TypeError, ValueError):
                            continue
                        if isinstance(v, str) and v and not v.isdigit():
                            pool_map[i] = v
            except Exception as e:
                if log:
                    log(f"      {pname}: locate 失败 {e}")
                continue

            if not pool_map:
                if log:
                    log(f"      {pname}: 池空（{cnt} 次引用，无法解析）")
                continue

            nxt, st = inline_positional(cur, pool_map, pool=pname)
            after = pool_ref_count(nxt, pname)
            if after < cnt:
                if log:
                    log(f"      {pname}: {cnt} -> {after} "
                        f"(折叠{st['folded']} 替换{st['replaced']})")
                cur = nxt
                progressed = True
                reports.append({
                    "pool": pname, "before": cnt, "after": after,
                    "folded": st["folded"], "replaced": st["replaced"],
                    "size": len(pool_map),
                })
            else:
                if log:
                    log(f"      {pname}: 无进展（{cnt} 次，池 {len(pool_map)} 项）")

        if not progressed:
            break

    return cur, reports


if __name__ == "__main__":
    # 自测：对已处理的 495 文件再跑一次多池
    OUT = Path(r"D:\work-jobs\bxs\gamehub-deliver\0495_Boxing_King_Title_Match")
    import json
    d = json.loads((OUT / "manifest.json").read_text(encoding="utf-8"))

    def log(s):
        print(s)

    for f in d["files"]:
        if f.get("class") != "jscrambler" or f.get("action") != "replaced":
            continue
        p = OUT / "files" / f["path"]
        if not p.exists():
            continue
        src = p.read_text(encoding="utf-8", errors="replace")
        pools = find_all_pools(src)
        before_total = sum(pool_ref_count(src, x) for x in pools)
        print(f"\n{'='*70}")
        print(f"{Path(f['path']).name}  pools={pools}")
        print(f"  总池引用: {before_total}")

        out, reps = process_all_pools(src, log)
        after_total = sum(pool_ref_count(out, x) for x in find_all_pools(out))
        print(f"  => 处理后总池引用: {after_total}")

        # 语法验证
        import subprocess, tempfile
        tf = Path(tempfile.gettempdir()) / "_mp.js"
        tf.write_text(out, encoding="utf-8")
        r = subprocess.run(["node", "--check", str(tf)], capture_output=True,
                           text=True, encoding="utf-8", errors="replace")
        print(f"  语法: {'PASS' if r.returncode == 0 else 'FAIL'}")
        if r.returncode:
            print(f"    {(r.stderr or '')[:200]}")
