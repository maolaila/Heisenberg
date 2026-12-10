"""清理 TASKS.md 的重复段落。"""
from pathlib import Path
import re

p = Path(r"C:\Heisenberg\TASKS.md")
t = p.read_text(encoding="utf-8")

# 删除 T-11 / T-12 的旧重复块（第二个出现）
old_block = """### T-11 反调试剥离
- `Proxy` / `performance` / `debugger` 检测需真执行
- 用 Playwright + hook，本地跑

### T-12 通用化
- `detect → locate → decode → deflatten → verify` 一条命令
- 按 Jscrambler 版本（v6/v7/v8）分支
- 交付"源码级可读"（非字节级相同）

"""

if old_block in t:
    t = t.replace(old_block, "", 1)
    print("已删除 T-11/T-12 重复块")

# 追加 T-17~T-23 收尾说明
ADD = """
### T-13 ~ T-23 多形态 + 搬家 + 通用验证 ✅ DONE

**形态自适应（T-13）**
- 实测 48 个样本：41 个 `S0_plain`（引擎，无需破解）、7 个 `S2_pool_flat`（真混淆）
- 判据：`drivers>=3 且 avg_case_gap<500` → 真平坦化；`gap>1300` → 业务 switch
- 反例验证：`_virtual_cc.js` 2.1MB 有 1302 个 case，但 gap=1348 → 一秒判定"未混淆"

**搬家到 calc（T-17~T-19）**
- 环境：codex 0.175.0 / claude 2.1.337 / python+依赖 / Tor 0.4.9.18 / git / 7z / rg
- 凭据直传，两家 CLI 均可调用
- `远程/remote.py`：run/bg/log/ls/pull/push
- Tor 常驻，出口 `192.42.116.13`
- 本地 35B `enable_thinking=false`，15.1 tok/s

**通用性验证（T-22）—— 核心成果**
- 119 款游戏**全部**因 Jscrambler 自检失败而打不开
- objects 结构：`objects/<sha[:2]>/<sha>`，96746 文件 9.77GB
- **随机 20 款验证：14/14 S2 破解 100% 通过**
- gid=191 关键案例：规则 47.1% → LLM 补到 100%，证明"规则+模型接力"闭环

**修复 8 个真 bug**
1. 池名硬编码 `A09`（6MB 包是 `t7Wq`）
2. `inline_positional` 未传 pool 参数
3. 同作用域重名（6 个变量都叫 arr）
4. 正则 `\\135` 被解成 `]`
5. 正则 `\\u2028` 解成真字符
6. `X[k]+=X[j]` 内联成 `"a"+="b"`
7. `split_cases` 只追 `{}` 深度
8. selfcheck 判据算错（4 项假 FAIL）

**报告**：`通用破解验证报告.md`、`JILI受保护清单.md`
"""

# 插到"## 明细"之前
if "### T-13 ~ T-23" not in t:
    t = t.replace("\n---\n\n## 明细", ADD + "\n---\n\n## 明细", 1)
    print("已加 T-13~T-23 收尾说明")

p.write_text(t, encoding="utf-8")
print("完成")
