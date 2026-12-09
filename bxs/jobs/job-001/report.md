# 验收报告 · job-001

模式 A ｜ 采集包里的隐藏行为：阈值后触发、每局至多一次、载荷形状正确

## 结论：通过

| 闸 | 结果 | 说明 |
|---|---|---|
| 1 领地证明 | ✓ | 3 片落回，越界 0 |
| 2 PSL 覆盖 | ✓ | 变形度 0.00% |
| 3 端到端 | ✓ | 6/6 |

条目：C0 2 / C1 3 / C2 1

## C0 硬闸
- 全过

## 未验证（进分子）
- C2-1

## 多余行为
- 无

## e2e
- ✓ one_per_session (rc=0)
- ✓ before_threshold_silent (rc=0)
- ✓ boundary_inclusive (rc=0)
- ✓ cross_session_independent (rc=0)
- ✓ payload_shape (rc=0)
- ✓ same_session_one_event (rc=0)

## 统一化
- 工具：minimal　改动 0 个文件　幂等：True
