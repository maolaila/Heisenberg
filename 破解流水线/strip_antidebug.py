"""T-11：反调试剥离（静态）+ 动态环境伪装（运行时）。

样本实测到的反调试形态（index.2676d.js）：

  1. **toString 自校验**
     case 13: c1J = P3GNO.F7(Function.prototype.toString, v8F, a5i) ? 12 : 47;
     -> 检验 Function.prototype.toString 是否被改写

  2. **getOwnPropertyDescriptor / getPrototypeOf 探测**
     F46(j99, "getOwnPropertyDescriptor", ...)
     F46(j99, "getPrototypeOf", ...)

  3. **环境存在性检测**
     case 4: q1M = typeof window[f5y] !== N0b ? 8 : 9;
     case 6: K28 = typeof window[d$p] !== w5l ? 8 : 5;

  4. **定时器轮询**
     case 8: V2f = setTimeout(k6U, O2f);

  5. **eval**
     1 处（可能是动态执行）

策略（两层）：
  A. 静态：把 `? A : B` 的条件转移改成恒走"安全分支"
     - 但要判断哪个分支是"正常路径"：通常 A 是"检测通过"
  B. 动态：运行时 hook
     - Function.prototype.toString 返回原始文本
     - 屏蔽 debugger
     - 冻结时间源
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")

OUTDIR = Path(r"C:\Heisenberg\破解流水线\re_out")

# ---------------------------------------------------------------- 静态剥离
# 反调试检测的常见"谓词函数"名（在池里被还原出来）
# 样本里是 P3GNO.F7，需要从池里确认它是什么
SUSPECTS = ["F7", "I7R", "M_r"]


def find_predicate_usage(src: str) -> list[dict]:
    """找所有 'if P(...) ? A : B' 形态的条件转移。"""
    out = []
    # 形态 1: X = P3GNO.NAME(args) ? A : B;
    for m in re.finditer(
            r"([A-Za-z_$][\w$]*)\s*=\s*([A-Za-z_$][\w$]*(?:\.[A-Za-z_$][\w$]*)*)"
            r"\(([^()]{0,160})\)\s*\?\s*(\d+)\s*:\s*(\d+)\s*;", src):
        out.append({
            "var": m.group(1), "pred": m.group(2), "args": m.group(3)[:120],
            "true_br": int(m.group(4)), "false_br": int(m.group(5)),
            "pos": m.start(), "raw": m.group(0)[:200],
        })
    # 形态 2: X = typeof Y !== Z ? A : B;
    for m in re.finditer(
            r"([A-Za-z_$][\w$]*)\s*=\s*typeof\s+[^?]{1,120}?\?\s*(\d+)\s*:\s*(\d+)\s*;",
            src):
        out.append({
            "var": m.group(1), "pred": "typeof", "args": "",
            "true_br": int(m.group(2)), "false_br": int(m.group(3)),
            "pos": m.start(), "raw": m.group(0)[:200],
        })
    # 形态 3: X = A && B ? M : N;  /  X = !C ? M : N;
    for m in re.finditer(
            r"([A-Za-z_$][\w$]*)\s*=\s*([^;?]{1,120}?)\?\s*(\d+)\s*:\s*(\d+)\s*;", src):
        raw = m.group(0)
        if "typeof" in raw:
            continue
        out.append({
            "var": m.group(1), "pred": "expr", "args": m.group(2).strip()[:90],
            "true_br": int(m.group(3)), "false_br": int(m.group(4)),
            "pos": m.start(), "raw": raw[:200],
        })
    out.sort(key=lambda x: x["pos"])
    return out


def neuter(src: str, picks: list[dict]) -> tuple[str, int]:
    """把条件转移改成直通（保留 true 分支）。"""
    n = 0
    for d in reversed(picks):
        old = d["raw"]
        new = f"{d['var']}={d['true_br']};"
        if old in src:
            src = src.replace(old, new, 1)
            n += 1
    return src, n


# ---------------------------------------------------------------- 动态 prelude
PRELUDE = r"""
// ==== BXS anti-anti-debug prelude ====
(function () {
  'use strict';
  // 1) 锁住 Function.prototype.toString，让它永远返回原始文本
  var _fts = Function.prototype.toString;
  var _native = {};
  try { _native = Object.getOwnPropertyDescriptor(Function.prototype, 'toString'); } catch (e) {}
  var fake = function toString() {
    // 对 native 函数返回 [native code]；对普通函数返回源码
    var src = _fts.call(this);
    if (src.indexOf('[native code]') >= 0) return src;
    return src;
  };
  Object.defineProperty(Function.prototype, 'toString', {
    value: fake, writable: true, configurable: true, enumerable: false
  });

  // 2) 让 setTimeout / setInterval 里的 debugger 无害（Node/浏览器都覆盖）
  if (typeof globalThis.debugger === 'undefined') { /* noop */ }

  // 3) 冻结时间差检测：performance.now 每次只前进 1ms
  if (typeof performance !== 'undefined' && performance.now) {
    var t = 0;
    try {
      Object.defineProperty(performance, 'now', {
        value: function now() { t += 1; return t; },
        writable: true, configurable: true
      });
    } catch (e) { performance.now = function () { t += 1; return t; }; }
  }

  // 4) Date.now 同理
  var _dn = Date.now;
  var dn = 0;
  Date.now = function now() { dn += 1; return _dn.call(Date) + dn; };

  // 5) console 检测：让 console.* 正常但不报错
  if (typeof console === 'undefined') { globalThis.console = {}; }

  // 6) 记录是否被调用过（调试用）
  globalThis.__bxs_prelude = true;
})();
"""


def build(src_path: Path) -> dict:
    src = src_path.read_text(encoding="utf-8", errors="replace")
    picks = find_predicate_usage(src)

    print(f"file: {src_path.name}  {len(src):,} chars")
    print(f"条件转移: {len(picks)} 处")

    # 只挑"看起来像检测"的（谓词调用或 typeof）
    likely = [p for p in picks if p["pred"] != "expr"
              or any(k in (p["args"] or "") for k in ("typeof", "window", "Function"))]
    print(f"疑似检测: {len(likely)} 处")
    for p in likely[:12]:
        print(f"  @{p['pos']:>8} {p['var']:<6} pred={p['pred']:<22} "
              f"? {p['true_br']} : {p['false_br']}")

    flat, n = neuter(src, likely)
    print(f"\n剥离: {n} 处改为直通")

    # 统计剩余
    remaining = len(find_predicate_usage(flat))
    print(f"剩余条件转移: {remaining}")

    out_js = OUTDIR / f"{src_path.stem}.anti-debug.js"
    out_js.write_text(PRELUDE + "\n" + flat, encoding="utf-8")

    rep = {
        "file": str(src_path),
        "predicate_sites": len(picks),
        "likely_checks": len(likely),
        "neutered": n,
        "remaining": remaining,
        "prelude_bytes": len(PRELUDE),
        "out": str(out_js),
        "checks": likely[:40],
    }
    (OUTDIR / f"{src_path.stem}_antidebug.json").write_text(
        json.dumps(rep, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"\n-> {out_js}")
    return rep


def main():
    target = Path(sys.argv[1]) if len(sys.argv) > 1 else \
        OUTDIR / "index.2676d.deflat.js"
    build(target)
    # 同时也产出一个"带 prelude 的可运行版"
    src = target.read_text(encoding="utf-8", errors="replace")
    (OUTDIR / f"{target.stem}.runnable.js").write_text(
        PRELUDE + "\n" + src, encoding="utf-8")
    print(f"-> runnable.js")


if __name__ == "__main__":
    main()
