"""按 config v3 修正 selfcheck。"""

from pathlib import Path

P = Path(__file__).resolve().parent / "autocrack.py"
t = P.read_text(encoding="utf-8")

NEW = '''def selfcheck(rep: dict, log: Log) -> tuple[bool, list[str]]:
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
        for m in re.finditer(r'"(?:[^"\\\\]|\\\\.)*"|\\'(?:[^\\'\\\\]|\\\\.)*\\'', src):
            cnt += len(re.findall(r"\\\\u[0-9a-fA-F]{4}|\\\\x[0-9a-fA-F]{2}", m.group(0)))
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
        pat = re.escape(pool_name) + r"\\[\\d+\\]"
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
'''

import re as _re
m = _re.search(r"\ndef selfcheck\(rep: dict, log: Log\).*?(?=\n# -+ 主流程|\ndef main\()",
               t, _re.S)
if not m:
    print("找不到 selfcheck")
    raise SystemExit(1)
t = t[:m.start()] + "\n" + NEW + t[m.end():]

# 把源码存进 rep 供 selfcheck 用
t = t.replace(
    '    src = inp.read_text(encoding="utf-8", errors="replace")\n'
    '    rep: dict = {"input": str(inp), "stages": [], "syntax_ok": True}',
    '    src = inp.read_text(encoding="utf-8", errors="replace")\n'
    '    rep: dict = {"input": str(inp), "stages": [], "syntax_ok": True,\n'
    '                 "_raw_src": src}')

t = t.replace(
    '    rep["final_metrics"] = metrics(cur)',
    '    rep["_final_src"] = cur\n'
    '    rep["final_metrics"] = metrics(cur)')

P.write_text(t, encoding="utf-8")
import py_compile
py_compile.compile(str(P), doraise=True)
print("autocrack.py selfcheck 已按 config v3 重写")
