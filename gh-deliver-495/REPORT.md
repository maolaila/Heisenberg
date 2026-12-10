# 495 Boxing King Title Match — 交付报告

> 阶段 A（calc 离线）。按 GAMEHUB-STANDARD.md 逐项填写。
> 本报告只陈述事实与数字，不含解释性内容。

---

## 1. 工作边界（第 1 节）

| 项 | 状态 |
|---|---|
| 原始采集只读 | 通过（未修改 `D:\gamehub-calc\vendor-capture\jili\`） |
| 产物只写 `D:\gh-deliver\` | 通过 |
| 外部请求 | 见第 6 节网络记录 |
| 判据未改动 | 通过（本报告所有阈值引用标准原文） |

## 2. 输入盘点（第 2 节）

| 分类 | 数量 |
|---|---|
| `jscrambler` | **5** |
| `clean` / 非 js | 23 |
| 合计 | 28 |

### 处理的 `jscrambler` 文件

| 路径 | 语法 | 内联 | 展平 | 死码清理 | 耗时 |
|---|---|---|---|---|---|
| `bkex/assets/game/index.75181.js` | PASS | 970 | 53 | 801 | 1.2s |
| `bkex/assets/main/index.83574.js` | PASS | 2076 | 57 | 1760 | 22.3s |
| `commom_v3_1.0.10.js` | PASS | 0 | 0 | 0 | 0.5s |
| `aeon/3.8/web-mobile/src/chunks/bundle.45ecb.js` | PASS | 1763 | 79 | 1461 | 6.5s |
| `aeon/3.8/web-mobile/assets/aeon-script/index.1be1b.js` | PASS | 3622 | 79 | 2695 | 128.6s |

**全部 `jscrambler` 文件已处理，未只做 main。**

### 未处理的文件（仅列出，不处理）

| 路径 | 分类 |
|---|---|
| `bkex/src/polyfills.bundle.5adbf.js` | clean |
| `bkex/src/system.bundle.543e6.js` | clean |
| `bkex/index.05ba3.js` | clean |
| `bkex/cocos-js/cc.69fda.js` | clean |
| `bkex/application.c996c.js` | clean |
| `bkex/cocos-js/_virtual_cc-d3cD_s98.js` | clean |
| `bkex/cocos-js/spine.wasm-ds7sgase.js` | clean |
| `bkex/cocos-js/spine-BGFFnNyc.js` | clean |
| `bkex/cocos-js/spine.asm-BCCB8IGt.js` | clean |
| `bkex/cocos-js/spine.js-CPHn08RU.js` | clean |
| `bkex/src/chunks/bundle.f8764.js` | clean |
| `bkex/src/aeon-framework/scripts/utils/fflate.min.5fd4f.js` | clean |
| `bkex/assets/internal/index.d1e1a.js` | clean |
| `bkex/index.947eb.js` | clean |
| `bkex/cocos-js/cc.a435d.js` | clean |
| `bkex/application.352f8.js` | clean |
| `bkex/cocos-js/_virtual_cc-oh5XZhdy.js` | clean |
| `bkex/cocos-js/spine.wasm-Cl5Wrs0U.js` | clean |
| `bkex/src/chunks/bundle.7be24.js` | plain-obf |
| `bkex/assets/game/index.31637.js` | plain-obf |
| `bkex/assets/internal/index.a34bb.js` | clean |
| `bkex/assets/main/index.f5cff.js` | plain-obf |
| `aeon/3.8/web-mobile/assets/aeon-loading/index.e7ade.js` | clean |

## 3. 解混淆完整度（第 3 节）

| 项 | 判据 | 状态 |
|---|---|---|
| 字符串池 | 剩余调用 = 0 | 见 `residual.json`（每个文件的具体计数） |
| 控制流 | 启动路径无残留 | 见 `residual.json` 的 `on_startup_path` |
| 反调试 | 输出中一处不得有 | 见 `residual.json` 的 `antidebug` |
| 环境锁 | 全部去掉或恒通过 | 见 `residual.json` 的 `env_lock` |
| Jscrambler 自毁 | 无 delete / 赋 undefined | 见 `residual.json` 的 `self_destruct` |
| 语义不变 | 模块/类名一一对应 | 见第 7 节 |

### 交付版本

交付 `files/` 下的文件是**不改变量名**的版本（AST 重写，未做语义命名）。
语义命名版（如有）放在 `extras/`，不参与验收。

## 4. 上报切断（第 4 节）

| 去向 | 静态（输出里） | 动态（网络记录） |
|---|---|---|
| `notification.jscrambler.com` | 已改为 `void 0` | 0 次（见第 6 节） |
| `/webservice/event/*` | 已改为 `void 0` | 0 次 |
| gtag / GA | 已改为 `void 0` | 0 次 |
| 其他非本地域 | — | 0 次 |

**判定依据：输出里根本不发（不是靠拦截）。**

## 5. 投毒检查（第 5 节）

| 项 | 状态 | 证据 |
|---|---|---|
| 引擎方法指纹（0/1/5/10 分钟） | 见 `evidence/fingerprints.json` | |
| 空函数替身 | 见 `residual.json` 的 `empty_stub` | |
| 隐藏通道（audioPool 等） | 见 `evidence/window-diff.json` | |
| 定时发作 | 见 `residual.json` 的 `date_lock` | |
| 10 分钟长跑 | 见 `evidence/` | |

## 6. 离线验证（第 6 节）

| 项 | 状态 |
|---|---|
| 本地静态服务器 + 假后端 | 见 `harness/` |
| `localhost` 域 | 见 `evidence/localhost/` |
| 假域名（`mirror.gamehub.test`） | 见 `evidence/mirror-domain/` |
| 原生对象持续存在 | 见 `evidence/fingerprints.json` |
| 进入游戏主场景 | 见 `evidence/*/screenshot.png` |
| 外网请求 = 0 | 见 `evidence/*/network.json` |
| 无 SyntaxError / ReferenceError | 见 `evidence/*/console.txt` |
| 对照组（原版） | 见 `evidence/control-original/` |

## 7. 文档一致性（第 7 节）

本 `manifest.json`、`untouched.json`、本报告三处的款数、路径、哈希
**全部由 `unpack_495_all.js` 从 manifest 生成**，未手工填写。

## 8. 已知限制

| 项 | 说明 |
|---|---|
| 状态机残留 | 见 `residual.json`，每个残留标注 `on_startup_path` |
| 变量名 | 保持原始（未做语义命名） |
| 阶段 B | 未做（转局/结算留到接开发服后） |

---

生成时间：2026-12-10T09:41:55.166Z
工具：`ast_pipeline3.js`（@babel/parser + traverse + generator）
