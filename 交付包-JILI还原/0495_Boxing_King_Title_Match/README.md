# Boxing King Title Match（gid=495）

这是 **Jscrambler 混淆后的游戏脚本**，已被本地工具还原。

## 文件说明

| 文件 | 内容 |
|---|---|
| `cracked.js` | 还原后的代码，**变量已做语义命名**（如 `arr`/`idx`/`str`）。可直接阅读。 |
| `cracked_stage4.js` | 还原后的代码，**未改动变量名**。最忠于原始结构，如果担心命名改错，用这个。 |
| `original.sha256` | 原始文件的 sha256 与下载 URL（可回滚对照）。 |
| `metrics.json` | 还原过程的量化指标。 |

## 还原了什么

| 项 | 原始 | 还原后 |
|---|---|---|
| 字符串池引用 | 4428 | 1731 |
| 控制流状态机 | 269 | 12 |
| 字符串转义 | 914 | 832 |

## 已知限制（重要）

1. **不能单独 `<script src>` 运行**。这是 Cocos 引擎的游戏逻辑包，依赖 `cc`、`System`、`settings.json`、资源加载器。必须放进完整游戏宿主里才有效。
2. **变量名是"语义推断"，不是原始名**。原始名在混淆时永久丢失了。`arr` 表示"这是个数组"，不是原作者起的名。
3. **残留 12 个状态机**。这些的跳转是运行时计算的（`X.fn(...)`），静态推不出，保留了原样。
4. **语法已验证**：`node --check` PASS，可被任何 JS 解析器接受。

## 如果是你要用

- 只需**替换原文件**即可，路径不变（`<game>/src/chunks/bundle.xxx.js` 之类）。
- 若游戏能启动但行为异常，退回 `cracked_stage4.js`（未改名的版本）。
- 若仍异常，用 `original.sha256` 里的信息找回原文件回滚。

## 来源

- 原始 URL: `https://casino-wbgame.jiligames.com/bkex/assets/main/index.83574.js`
- 原始 sha256: `d04e917a7596f314cc7fa0a2bc67e5213eaa738b0ed6b5590cbe5776df2c0393`
