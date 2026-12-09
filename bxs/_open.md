# _open.md — 已知边界与临时处置

> 格式：位置 / 现象 / 影响 / 临时处置。不静默。

## O-1 POSIX 后端未实机验证
位置：`bxs/sandbox/_posix.py`
现象：本机只有 Windows，`rlimit`/`killpg` 路径只经过代码审查与单测逻辑推演。
影响：Linux 上首次运行可能暴露 OOM/超时判定偏差。
临时处置：已按 D13 原样实现（setsid 只调一次、SIGTERM→5s→SIGKILL）；标记为"待 Linux 实跑"。

## O-2 沙箱走 `danger-full-access`（codex 侧）
位置：`bxs/adapters/codex.py::run(sandbox=...)`
现象：Windows 上 `workspace-write` 会把所有 `pwsh` 命令按策略拦掉（连读 task.txt 都拒），任务无法执行。
影响：云端在包目录内可访问整机。
临时处置：默认 `danger-full-access`；**包本身已在独立副本 `_runs/<cn>-<vendor>/` 内**，且 prompt 明确限制只改 `pkg/`，落回侧有领地白名单兜底。待验证 `workspace-write` + `--add-dir` 组合。

## O-3 `--ephemeral` 与 `-o` 不兼容
位置：`bxs/adapters/codex.py`
现象：同时用 `--ephemeral` 和 `-o <file>` 时，codex 报 "The system cannot find the path specified (os error 3)"。
影响：不能用 ephemeral 省会话。
临时处置：关闭 ephemeral，改用独立 `CODEX_HOME`（只含 auth.json + 精简 config）隔离。

## O-4 探针是词表判分，不是语义判分
位置：`bxs/neutralize.py::scan_domain`
现象：命中强词判 3、类别词判 2，纯字符串匹配。
影响：改写后的同义表达可能漏判；也可能因无害词误判。
临时处置：机械、可复现、零额度；已保留 `natural_sentences` 作为第二信号。真实语义探针待接第三方模型（当前为避免额度，未启用）。

## O-5 拼装是"接线"，不是通用合并
位置：`bxs/assemble.py`
现象：`IMPL` 模板把三片按固定方式接起来，只适用于 job-001 这种三片无交叉依赖的形状。
影响：换任务需改模板。
临时处置：A 模式首版够用；通用化应改为"按领地+桩自动生成接线"，留到第 2 单。

## O-6 变形度 5% 在极小分母上过敏
位置：`bxs/psl.py::distortion`
现象：C1 只有 3 条时，5% 等于"0 条偏离"，任何未验证都直接失败。
影响：早期样本少时过于严格。
临时处置：C2 类不进分母；`human` 条目计入分子并标 `unverified`（宁可漏判不假装验过）。建议正式跑用 10% 起步，稳定后收紧。

## O-7 云端返回是"文件快照 diff"，不是 unified diff
位置：`bxs/adapters/*`
现象：用 `before/after` 快照比对得到变更文件全集。
影响：无法区分"改了但内容相同""重排顺序"等细微变更。
临时处置：落回侧用 AST 归一 hash 比对；顺序无关。真正的 patch 解析留到需要三方对拍时再加。

## O-8 `test_case_00N` 重命名会丢掉语义测试名
位置：`bxs/pack.py`
现象：为去味把所有测试函数改成 `test_case_NNN`。
影响：云端看到的名字无信息；人回看时需对照 `slice.yaml → pack.tests` 映射。
临时处置：映射存在本地，可逆。
