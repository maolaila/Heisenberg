# 语料库索引

生成时间: 2026-12-12T22:49:29.505Z

## 统计

| 项 | 数 |
|---|---|
| 总条目 | 9 |
| 含代码 | 7 |
| 成功 | 8 |
| 失败 | 1 |

## 条目

| id | 来源 | 代码 | 结果 | 备注 |
|---|---|---|---|---|
| `dynamic-key` | slice | 无 | ❌ | cwd 在项目目录被拒 |
| `dynamic-key2` | slice | 有 | ✅ | 换空 cwd 后成功，指出 setter + if(!r)return undefined |
| `iife-check` | slice | 无 | ✅ | 识别为取全局对象 |
| `loop-shape` | slice | 有 | ✅ | 42分钟判断与实测一致；给出 started 守卫 |
| `which-1e9` | slice | 有 | ✅ | 确认只有 2 个真炸弹 |
| `wrap-reduce` | slice | 有 | ✅ | 错误从 1:1776 前移到 1:12212 |
| `gen_preload` | toolgen | 有 | ✅ | 140行，三验通过 |
| `apply_preload` | toolgen | 有 | ✅ | 138行，3 fixture 自测 PASS，主动指出规格缺陷 |
| `diag_s1` | toolgen | 有 | ✅ | 20KB 运行时诊断器 |

## 用途

微调本地模型时的训练数据：
- 输入：`prompt`（去味后的 20-40 行片段 + 问题）
- 输出：`answer` / `code_file`（Claude 的方案）
- 标签：`outcome_ok`（实测是否真的修好）

**只保留成功的做正样本，失败的做负样本。**