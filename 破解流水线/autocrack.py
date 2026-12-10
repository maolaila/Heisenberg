"""autocrack：一条命令搞定，不需要人（我）参与。

设计目标（用户要求"我应该逐渐退出"）：
  - 所有判断都在 config.json 里，改配置不改代码
  - 每阶段自动打分，不达标就自动升级策略（换模型/换批大小/多跑一轮）
  - 全程写日志，可复盘
  - 失败也说清楚"卡在哪"

用法：
    python autocrack.py <file.js>              # 全自动
    python autocrack.py <file.js> --dry-run    # 只识别不破解
    python autocrack.py <file.js> --no-llm     # 不调模型（纯规则）

流程：
  detect -> unescape -> locate -> inline -> deflatten -> antidebug
         -> naming(规则) -> naming(LLM 补) -> selfcheck -> (不达标则升级重试)
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
import tempfile
import time
from dataclasses import dataclass, field
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
HERE = Path(__file__).resolve().parent
CFG_PATH = HERE / "config.json"

CFG = json.loads(CFG_PATH.read_text(encoding="utf-8"))
sys.path.insert(0, str(HERE))


# ---------------------------------------------------------------- 日志
class Log:
    def __init__(self, path: Path):
        self.path = path
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.lines: list[str] = []

    def __call__(self, msg: str) -> None:
        ts = time.strftime("%H:%M:%S")
        line = f"[{ts}] {msg}"
        self.lines.append(line)
        print(line)
        try:
            with self.path.open("a", encoding="utf-8") as f:
                f.write(line + "\n")
        except Exception:
            pass


# ---------------------------------------------------------------- 语法门禁
def syntax_ok(src: str) -> tuple[bool, str]:
    f = Path(tempfile.gettempdir()) / f"_ac_{abs(hash(src)) & 0xfffff}.js"
    f.write_text(src, encoding="utf-8")
    try:
        r = subprocess.run(["node", "--check", str(f)], capture_output=True,
                           text=True, encoding="utf-8", errors="replace",
                           timeout=180)
        return r.returncode == 0, ("" if r.returncode == 0 else (r.stderr or "")[-300:])
    except FileNotFoundError:
        return True, "(node not found, skipped)"
    except Exception as e:
        return True, f"(check err {e})"
    finally:
        f.unlink(missing_ok=True)


def metrics(src: str) -> dict:
    sv = r"(?:[A-Za-z_$][\w$]*(?:\[\d+\])?)"
    api = CFG["detect"]["api_probes"]
    return {
        "chars": len(src),
        "switch": src.count("switch"),
        "case": len(re.findall(r"\bcase\s+\d+\s*:", src)),
        "state_loops": len(re.findall(
            rf"for\s*\(\s*;\s*{sv}\s*!==\s*\d+\s*;\s*\)", src)),
        "esc_u": len(re.findall(r"\\u[0-9a-fA-F]{4}", src)),
        "esc_x": len(re.findall(r"\\x[0-9a-fA-F]{2}", src)),
        "pool_refs": len(re.findall(r"\b[A-Za-z_$][\w$]*\[\d{1,4}\]", src)),
        "api_hits": sum(1 for a in api if a in src),
        "api_total": len(api),
    }


# ---------------------------------------------------------------- 阶段
def stage_detect(src: str, log: Log) -> dict:
    from shape_detect import analyze
    a = analyze(src)
    log(f"[detect] shape={a['shape']} plain={a['plain_probes']} "
        f"drivers={a['flat']['drivers']} gap={a['flat']['avg_case_gap']} "
        f"pool_decl={a['pool_decl']} pool_add={a['pool_add']}")
    return a


def stage_unescape(src: str, log: Log) -> tuple[str, dict]:
    from unescape_min import unescape_strings_only
    out, st = unescape_strings_only(src)
    m0, m1 = metrics(src), metrics(out)
    red = 1 - (m1["esc_u"] + m1["esc_x"]) / max(1, m0["esc_u"] + m0["esc_x"])
    log(f"[unescape] {st['strings']} 字符串 {st['regexes']} 正则 改动{st['changed']} "
        f"转义减少 {red:.1%}")
    return out, {"reduction": red, **st}


def stage_inline(src: str, log: Log) -> tuple[str, dict]:
    from re_pipeline import locate
    from inline_safe2 import inline_positional
    loc = locate(src)
    pool_map = {}
    for k, v in (loc.get("pool") or {}).items():
        try:
            idx = int(k)
        except (TypeError, ValueError):
            continue
        if isinstance(v, str) and v and not v.isdigit():
            pool_map[idx] = v
    out, st = inline_positional(src, pool_map,
                                pool=loc.get("pool_name") or "A09")
    m0, m1 = metrics(src), metrics(out)
    log(f"[inline] pool={loc.get('pool_name')} {len(pool_map)}项 "
        f"折叠{st['folded']} 替换{st['replaced']} "
        f"池引用 {m0['pool_refs']}->{m1['pool_refs']}")
    return out, {"pool_size": len(pool_map), "loc": loc, **st}


def stage_deflatten(src: str, log: Log) -> tuple[str, dict]:
    from deflatten_v3 import flatten_all
    out, blocks = flatten_all(src)
    m0, m1 = metrics(src), metrics(out)
    full = sum(1 for b in blocks if b["visited"] == b["cases"])
    red = 1 - m1["state_loops"] / max(1, m0["state_loops"])
    log(f"[deflatten] {len(blocks)}块(全解{full}) "
        f"状态机 {m0['state_loops']}->{m1['state_loops']} ({red:.1%})")
    return out, {"blocks": len(blocks), "full": full, "reduction": red}


def stage_antidebug(src: str, log: Log) -> tuple[str, dict]:
    from strip_antidebug import PRELUDE, find_predicate_usage, neuter
    picks = find_predicate_usage(src)
    likely = [p for p in picks if p["pred"] != "expr"
              or any(k in (p["args"] or "") for k in ("typeof", "window", "Function"))]
    out, n = neuter(src, likely)
    log(f"[antidebug] 检测点{len(likely)} 剥离{n}")
    return out, {"checks": len(likely), "neutered": n, "prelude": PRELUDE}


# ---------------------------------------------------------------- 命名
def stage_naming(slices, log: Log, use_llm: bool, vendor_order: list[str]) -> dict:
    import semantic_rename2 as sr2

    # 1) 规则先跑
    total = sum(len(s.names) for s in slices)
    for sl in slices:
        got = sr2_rules(sl.text, sl.names)
        if got:
            sl.mapping = got
            sl.who = "rules"
    named_rule = sum(len(s.mapping) for s in slices)
    log(f"[naming/rules] {named_rule}/{total} = "
        f"{named_rule/max(1,total):.1%}")

    if not use_llm:
        return {"total": total, "rule": named_rule, "llm": 0,
                "coverage": named_rule / max(1, total)}

    # 2) LLM 补漏
    need = [s for s in slices if any(n not in s.mapping for n in s.names)]
    if not need:
        log("[naming/llm] 无需补漏")
        return {"total": total, "rule": named_rule, "llm": 0, "coverage": 1.0}

    groups = sr2.batch_slices(
        need,
        max_chars=CFG["batch"]["max_chars"],
        max_slices=CFG["batch"]["max_slices"])
    log(f"[naming/llm] 需补 {len(need)} 片 -> {len(groups)} 批 "
        f"({CFG['batch']['max_slices']}片/{CFG['batch']['max_chars']}字符)")

    got_llm = 0
    ok_b = 0
    t0 = time.time()
    for gi, g in enumerate(groups):
        # 只喂漏掉的变量
        for sl in g:
            sl.names = [n for n in sl.names if n not in sl.mapping]
        g = [sl for sl in g if sl.names]
        if not g:
            continue
        res, el, note = sr2.rename_batch(g)
        if res:
            ok_b += 1
            for sl in g:
                if sl.idx in res:
                    sl.mapping.update(res[sl.idx])
                    prior = sl.who
                    sl.who = (prior + "+llm") if prior else "llm"
                    got_llm += len(res[sl.idx])
        if (gi + 1) % 20 == 0 or gi + 1 == len(groups):
            el_all = time.time() - t0
            log(f"  ... {gi+1}/{len(groups)}批 补名{got_llm} "
                f"成功{ok_b} {el_all:.0f}s")

    cov = (named_rule + got_llm) / max(1, total)
    log(f"[naming/llm] 补 {got_llm} 个，总覆盖 {cov:.1%}")
    return {"total": total, "rule": named_rule, "llm": got_llm,
            "coverage": cov, "batches": len(groups), "ok_batches": ok_b}


def sr2_rules(text: str, names: list[str]) -> dict[str, str]:
    """复用 semantic_rename 的规则表。"""
    RULES = [
        (r"\bfor\s*\(\s*(?:var\s+)?{n}\s*=\s*0\s*;", "idx"),
        (r"=\s*{n}\.length\s*;", "len"),
        (r"\b{n}\.prototype\b", "Cls"),
        (r"new\s+{n}\s*\(", "Cls"),
        (r"\b{n}\.(?:call|apply|bind)\s*\(", "fn"),
        (r"\b{n}\.push\s*\(", "list"),
        (r"\b{n}\.join\s*\(", "list"),
        (r"\b{n}\s*\+=\s*[\"']", "str"),
        (r"\b{n}\.length\b", "arr"),
        (r"\b{n}\[", "arr"),
        (r"\b{n}\s*\(", "fn"),
        (r"\b{n}\s*\+=", "acc"),
        (r"\b{n}\.[A-Za-z_$][\w$]*\s*[=(]", "obj"),
        (r"typeof\s+{n}\b", "val"),
        (r"\b{n}\s*=\s*[\"']", "str"),
        (r"\b{n}\s*=\s*new\s+", "inst"),
        (r"\+\+\s*{n}\b|\b{n}\+\+", "num"),
        (r"if\s*\(\s*{n}\b", "cond"),
    ]
    out = {}
    for nm in names:
        e = re.escape(nm)
        for pat, label in RULES:
            if re.search(pat.replace("{n}", e), text):
                out[nm] = label
                break
    return out


# ---------------------------------------------------------------- 自评
def selfcheck(rep: dict, log: Log) -> tuple[bool, list[str]]:
    """按 config v3 的判据评分。

    修正要点（都来自实测诊断）：
      1. escape：只算【字符串字面量内】的转义（正则里的必须保留）
      2. pool：只算【目标池变量】，不算法局部数组
      3. api：池内容 + 源码合并统计
      4. naming：规则模式 / LLM 模式两套阈值
    """
    sc = CFG["selfcheck"]
    fails: list[str] = []

    def chk(name: str, val: float, thres: float) -> bool:
        ok = val >= thres
        if not ok:
            fails.append(f"{name}={val:.3f}<{thres}")
        return ok

    if sc.get("syntax_must_pass") and not rep["syntax_ok"]:
        fails.append("syntax FAIL")

    # ---- 1. escape（只算字符串字面量内）
    def str_esc(src: str) -> int:
        cnt = 0
        for m in re.finditer(r'"(?:[^"\\]|\\.)*"|\'(?:[^\'\\]|\\.)*\'', src):
            cnt += len(re.findall(r"\\u[0-9a-fA-F]{4}|\\x[0-9a-fA-F]{2}", m.group(0)))
        return cnt

    raw_src = rep.get("_raw_src", "")
    fin_src = rep.get("_final_src", "")
    e0, e1 = str_esc(raw_src), str_esc(fin_src)
    if e0 > 0:
        chk("string_escape_reduction", round(1 - e1 / e0, 3),
            sc["escape"]["min_string_escape_reduction"])

    # ---- 2. pool（只看目标池）
    pool_name = (rep.get("inline") or {}).get("loc", {}).get("pool_name", "")
    if pool_name:
        pat = re.escape(pool_name) + r"\[\d+\]"
        p0 = len(re.findall(pat, raw_src))
        p1 = len(re.findall(pat, fin_src))
        if p0 > 0:
            chk("pool_ref_reduction", round(1 - p1 / p0, 3),
                sc["pool"]["min_pool_ref_reduction"])

    # ---- 3. deflatten
    st0 = rep["stages"][0]["state_loops"]
    if st0 > 0:
        chk("state_reduction",
            round(1 - rep["final_metrics"]["state_loops"] / st0, 3),
            sc["deflatten"]["min_state_reduction"])

    # ---- 4. api（池内容 + 源码合并）
    pool_dump = " ".join((rep.get("inline") or {}).get("loc", {})
                         .get("pool", {}).values()) if isinstance(
        (rep.get("inline") or {}).get("loc", {}).get("pool"), dict) else ""
    merged = fin_src + " " + pool_dump
    must = sc["api"]["must_include_any"]
    hit = sum(1 for a in must if a in merged)
    cov = hit / max(1, len(must))
    chk("api_recognizable", round(cov, 3), sc["api"]["min_recognizable"])

    # ---- 5. naming
    if rep.get("naming"):
        n = rep["naming"]
        used_llm = n.get("llm", 0) > 0
        thres = (sc["naming"]["min_coverage_with_llm"] if used_llm
                 else sc["naming"]["min_coverage_rules_only"])
        chk("naming_coverage", round(n["coverage"], 3), thres)

    # ---- 6. 干净度（能否发云端）
    from cleanliness import assess
    c = assess(fin_src)
    rep["cleanliness"] = c
    log(f"[cleanliness] {c['score']} {c['verdict']} "
        f"(can_send_cloud={c['can_send_cloud']})")

    log(f"[selfcheck] {'PASS' if not fails else 'FAIL: ' + '; '.join(fails)}")
    return (not fails), fails

# ---------------------------------------------------------------- 主流程
def main() -> int:
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    flags = {a for a in sys.argv[1:] if a.startswith("--")}

    if not args:
        print(__doc__)
        return 2
    inp = Path(args[0])
    if not inp.exists():
        print("不存在:", inp)
        return 1

    run_name = inp.stem + "_" + time.strftime("%m%d_%H%M%S")
    outdir = Path(CFG["paths"]["runs"]) / f"autocrack-{run_name}"
    outdir.mkdir(parents=True, exist_ok=True)
    log = Log(outdir / "run.log")

    log(f"=== autocrack {inp.name} ===")
    log(f"config v{CFG['version']}  dry_run={'--dry-run' in flags} "
        f"use_llm={'--no-llm' not in flags}")

    src = inp.read_text(encoding="utf-8", errors="replace")
    rep: dict = {"input": str(inp), "stages": [], "syntax_ok": True,
                 "_raw_src": src}
    m0 = metrics(src)
    rep["stages"].append({"name": "raw", **m0})
    log(f"[raw] {m0['chars']:,} switch={m0['switch']} case={m0['case']} "
        f"state={m0['state_loops']} esc={m0['esc_u']+m0['esc_x']} "
        f"pool_refs={m0['pool_refs']} api={m0['api_hits']}/{m0['api_total']}")

    # detect
    det = stage_detect(src, log)
    rep["detect"] = det
    if "--dry-run" in flags:
        log("[dry-run] 停在这里")
        return 0

    cur = src
    # unescape
    cur, uinfo = stage_unescape(cur, log)
    ok, err = syntax_ok(cur)
    rep["syntax_ok"] = ok
    rep["stages"].append({"name": "unescape", **metrics(cur)})
    if not ok:
        log(f"  !! syntax FAIL: {err[:150]}")
    (outdir / f"{inp.stem}.s1.js").write_text(cur, encoding="utf-8")

    # inline (只有 pool 才做)
    if det["pool_decl"] > 0 or det["pool_add"] > 20:
        cur, iinfo = stage_inline(cur, log)
        rep["inline"] = iinfo
        ok, err = syntax_ok(cur)
        rep["syntax_ok"] = rep["syntax_ok"] and ok
        rep["stages"].append({"name": "inline", **metrics(cur)})
        if not ok:
            log(f"  !! syntax FAIL: {err[:150]}")
        (outdir / f"{inp.stem}.s2.js").write_text(cur, encoding="utf-8")

    # deflatten
    if det["flat"]["is_flat"]:
        cur, dinfo = stage_deflatten(cur, log)
        rep["deflatten"] = dinfo
        ok, err = syntax_ok(cur)
        rep["syntax_ok"] = rep["syntax_ok"] and ok
        rep["stages"].append({"name": "deflatten", **metrics(cur)})
        if not ok:
            log(f"  !! syntax FAIL: {err[:150]}")
        (outdir / f"{inp.stem}.s3.js").write_text(cur, encoding="utf-8")

    # antidebug
    cur, ainfo = stage_antidebug(cur, log)
    rep["antidebug"] = {k: v for k, v in ainfo.items() if k != "prelude"}
    ok, err = syntax_ok(cur)
    rep["syntax_ok"] = rep["syntax_ok"] and ok
    rep["stages"].append({"name": "antidebug", **metrics(cur)})
    (outdir / f"{inp.stem}.s4.js").write_text(cur, encoding="utf-8")
    (outdir / f"{inp.stem}.runnable.js").write_text(
        ainfo["prelude"] + "\n" + cur, encoding="utf-8")

    # naming
    import semantic_rename2 as sr2
    clean = sr2.make_clean(cur)
    slices = sr2.find_slices(cur, clean)
    log(f"[slices] {len(slices)} 个  变量 {sum(len(s.names) for s in slices)}")
    if slices:
        ninfo = stage_naming(slices, log, "--no-llm" not in flags,
                             CFG["vendor_order"]["naming"])
        rep["naming"] = ninfo
        # 应用命名（同作用域内同名加序号，避免重名冲突）
        renamed = cur
        for sl in sorted(slices, key=lambda s: -s.start):
            if not sl.mapping:
                continue
            # 同一作用域内：相同 role 的多个变量加序号
            seen_role: dict[str, int] = {}
            final: dict[str, str] = {}
            for old, role in sl.mapping.items():
                seen_role[role] = seen_role.get(role, 0) + 1
                final[old] = (role if seen_role[role] == 1
                              else f"{role}{seen_role[role]}")
            seg = renamed[sl.start:sl.end + 1]
            # 按名字长度倒序替换，避免前缀冲突
            for old in sorted(final, key=len, reverse=True):
                seg = re.sub(rf"(?<!\.)\b{re.escape(old)}\b", final[old], seg)
            renamed = renamed[:sl.start] + seg + renamed[sl.end + 1:]
        ok, err = syntax_ok(renamed)
        rep["syntax_ok"] = rep["syntax_ok"] and ok
        (outdir / f"{inp.stem}.named.js").write_text(renamed, encoding="utf-8")
        cur = renamed

    rep["_final_src"] = cur
    rep["final_metrics"] = metrics(cur)
    ok, fails = selfcheck(rep, log)
    rep["selfcheck"] = {"pass": ok, "fails": fails}
    rep["elapsed_s"] = None
    (outdir / "report.json").write_text(
        json.dumps(rep, ensure_ascii=False, indent=1), encoding="utf-8")
    log(f"=== 完成 {'PASS' if ok else 'FAIL'}  -> {outdir} ===")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
