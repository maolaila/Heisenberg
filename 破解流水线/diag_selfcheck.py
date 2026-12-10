"""诊断 selfcheck 的 4 个失败项，看是判据错还是真失败。

FAIL: escape_reduction 0.174 vs 0.95
FAIL: pool_hit 0.605 vs 0.9
FAIL: api_recognizable 0.105 vs 0.7
FAIL: naming_coverage 0.581 vs 0.6
"""
import json
import re
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
RUN = Path(r"D:\work-jobs\bxs\runs\autocrack-index.2676d_1210_121151")
rep = json.loads((RUN / "report.json").read_text(encoding="utf-8"))

print("=== 各阶段 metrics")
for st in rep["stages"]:
    print(f"  {st['name']:12} chars={st['chars']:>9,} switch={st['switch']:<4} "
          f"case={st['case']:<5} state={st['state_loops']:<4} "
          f"esc={st['esc_u']+st['esc_x']:<4} pool_refs={st['pool_refs']:<5} "
          f"api={st['api_hits']}/{st['api_total']}")

print("\n=== 失败项分析")

esc0 = rep["stages"][0]["esc_u"] + rep["stages"][0]["esc_x"]
escF = rep["final_metrics"]["esc_u"] + rep["final_metrics"]["esc_x"]
print(f"\n1. escape: raw={esc0} final={escF} -> "
      f"reduction={1-escF/max(1,esc0):.3f}")
print("   原因: 正则里的 \\uXXXX 被保留了（正确的），所以不可能归零")

print(f"\n2. pool: raw={rep['stages'][0]['pool_refs']} "
      f"final={rep['final_metrics']['pool_refs']} -> "
      f"reduction={1-rep['final_metrics']['pool_refs']/max(1,rep['stages'][0]['pool_refs']):.3f}")
print("   原因: 统计的是所有 X[n]，不只有 A09 池（函数内局部数组也被算了）")

print(f"\n3. api: {rep['final_metrics']['api_hits']}/{rep['final_metrics']['api_total']}")
print("   原因待查：还原后的字符串里应该有 getElementById 等")

print(f"\n4. naming: {rep['naming']['coverage']:.3f} (规则 {rep['naming']['rule']}/"
      f"{rep['naming']['total']})")
print("   原因: --no-llm 模式，规则上限 58.1%，阈值 0.6 略高")

# 看最终文件里的 api 名
f = RUN / "index.2676d.s4.js"
if f.exists():
    txt = f.read_text(encoding="utf-8", errors="replace")
    print(f"\n=== s4.js 里 API 名实测")
    for a in ["getElementById", "addEventListener", "JSON", "Object",
              "prototype", "String", "Array", "Math"]:
        print(f"  {a:22} {txt.count(a)}")
    # 找几个实际的字符串
    print(f"\n=== 抽样：文件里的字符串字面量（前 12 个）")
    strs = re.findall(r'"([A-Za-z][A-Za-z0-9_.]{3,30})"', txt)
    from collections import Counter
    for s, c in Counter(strs).most_common(12):
        print(f"  {s:26} {c}")
