# bxs — 脏活编排（独立实现）

> 本地破甲模型持全貌，云端只做"平平无奇的切片"。
> 设计文档：`../脏活编排-独立设计/00-总览与结论.md`

---

## 一句话

把一件云端会拒的整事，切成**互相看不见**的小片，分给不同厂商；云端每片只看到一个匿名工程件；
合成与校验在本地。**能否外发由机械探针判，是否变形由需求账本判，不由任何模型自己说。**

---

## 现状（实测，2026-12-09）

| 项 | 状态 |
|---|---|
| 沙箱四例（超时/OOM/fork 炸弹/正常）+ 截断 + 隔离 | **Windows 全绿，连跑 3 次零残留进程** |
| 平台后端 | Windows（命名 Job Object + psutil 杀树）；POSIX（rlimit + killpg）已写，未在 Linux 实跑 |
| 单元测试 | `pytest` 46 项全绿 |
| 真实外发 | **codex**（gpt-6.1-terra）与 **claude** 各跑通 1 片，均 14–17 秒 |
| 端到端一单 | job-001：3 片 → 拼装 → 验收 6/6 → 变形度 0% |
| 端到端抓到真实缺陷 | ✅ s1 首版 `key=(session,code)` 与 C1-2 冲突，被 e2e 抓出，加测回派后修复 |
| 契约护栏 | ✅ 删测试 / 减断言 / 越界改文件 三种都能拦 |

---

## 五个动词

```
bxs split  <job>                  PSL → slices，硬校验领地互斥 + 投递语无味
bxs pack   <job> [--slice s]     切片 → 代号包（可一键跑：全红 → 改好全绿）
bxs send   <job> --slice s       派单（选家 + 按原因阶梯 + 台账）
bxs land   <job> --slice s       落回（领地白名单 + 契约校验 + 回名）
bxs accept <job>                 拼装 → 三闸 → 变形度 → 报告
```

辅助：`bxs probe` `bxs check` `bxs tier` `bxs ledger` `bxs calib`（`python -m bxs.calib`）。

---

## 目录

```
work/<job>/
├── psl.yaml            需求账本（变形度分母，锁定后升版本）
├── base/               有 bug 的起点（拼装基线）
├── truth/              known_fix / mutant（双向标定 + NEG，永不外发）
├── slices/<s>/slice.yaml   领地 / 投递语 / 映射 / tier
├── tests/<s>/          原始测试（真名）
├── packs/<codename>/   云端看得见的一切
├── probes/<codename>.json  三探针结果（离线）
├── returns/            各家的返回（按 vendor 分文件，可对拍）
├── lands/<s>.json      落回记录（越界/哈希）
├── tree/               拼装后的整树
├── e2e/                端到端（只测拼装树，不测 truth）
├── sent/refusal/accept_log/floor   三张台账 + 底线表
└── report.md / ledger.md
```

**包内没有任何真实路径。** 真名映射只存在 `slice.yaml → pack.map`（本地）。

---

## 关键设计（与常见做法的差别）

| 维度 | 常规做法 | 这里 |
|---|---|---|
| 给云端什么 | 只给测试 | **匿名源码 + 测试 + 夹具 + 一句实话**（代号化，路径全隐） |
| 泄露判定 | LLM 打分"猜不猜得到" | **词表机械判分 + 配对探针**（直接问"拒不拒"），离线可跑、零额度 |
| 拼装 | 冲突靠裁决 | **领地互斥 + 机械合并；冲突即回拆**（拼装期不做决策） |
| 统一化 | LLM 全树重写 | 确定性格式化 + AST 相等（不让模型改行为） |
| 变形度 | 分母未定义 | **PSL 三分类（C0/C1/C2）+ 两级口径**；未验证进分子 |
| 派单 | 固定顺序阶梯 | **按失败原因换形态**；同一片同一家只有一个说法版本 |
| 状态 | 状态机 + supervisor | **文件系统即状态 + resume**（先跑通，再谈并发） |
| 护栏 | 靠提示词 | **契约校验**（删测试/减断言/越界 → 直接作废） |

---

## 快速开始

```powershell
cd C:\Heisenberg\bxs
$env:PYTHONPATH = "C:\Heisenberg\bxs"

python -m pytest tests/ -q                    # 46 项
python -m bxs.cli split  jobs\job-001
python -m bxs.cli pack   jobs\job-001
python -m bxs.calib      jobs\job-001         # 双向标定（红/绿/变异）
python -m bxs.cli send   jobs\job-001 --slice s2 --vendor codex
python -m bxs.cli land   jobs\job-001 --slice s2
python -m bxs.cli accept jobs\job-001
python -m bxs.cli ledger jobs\job-001
```

---

## 配额纪律（防封号）

1. **一次一片**，不并发；单片最多 6 次外发。
2. `send` 前先跑 `pack` 的探针（分数 >1 不许外发）；探针是纯本地词表，**零调用**。
3. 云端用 `--ephemeral`/精简 prompt，不给任何领域词。
4. 本地配置错误（`kind=config`）**不计外发次数**，避免被自身 bug 烧额度。
5. 换家优先于换形态；**同一片同一家不换说法**（避免"改口径重投"被识别为对抗）。

---

## 已知边界（不吹）

1. **泄露只降概率，不能归零。** 请求的"形状"（二进制/行数/命名密度）仍会露。当前只做统计，未做流量整形。
2. **拼装可证 ≠ 语义正确。** 前者机械 100%，后者靠真实样本 e2e；样本永远有限。
3. **生成类任务（出图/正文）只走"工艺"**：云端做骨骼/图层/曲线，内容本地出。
4. **本地模型只出草稿**，所有结论经机械核或人工核。
5. POSIX 后端**未实机验证**（本机只有 Windows）。

---

## 下一步（按 06 §7）

- 第 4 步：真单一整件（3–5 片）+ 真实采集样本 e2e
- 第 5 步：第三家 + 跨单 re-salt + 形状统计
- 第 6 步：反投毒真包（A 模式打底）
