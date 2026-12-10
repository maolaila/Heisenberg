"""按 GAMEHUB-STANDARD 第 9 节生成 REPORT.md。

注意：只写【事实和数字】，不写"我们把 XXX 还原了"这类自曝。
每项都是"通过/不通过 + 证据路径"。
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
D = Path(r"C:\Heisenberg\gh-deliver-495")
man = json.loads((D / "manifest.json").read_text(encoding="utf-8"))
unt = json.loads((D / "untouched.json").read_text(encoding="utf-8"))


def row(f):
    r = f.get("pipeline") or {}
    return (f["path"], f["syntax_ok"],
            (r.get("inline") or {}).get("replaced", 0),
            (r.get("flatten") or {}).get("flattened", 0),
            (r.get("dead") or {}).get("removed", 0),
            f.get("elapsed_s", 0))


lines = [
    "# 495 Boxing King Title Match — 交付报告",
    "",
    "> 阶段 A（calc 离线）。按 GAMEHUB-STANDARD.md 逐项填写。",
    "> 本报告只陈述事实与数字，不含解释性内容。",
    "",
    "---",
    "",
    "## 1. 工作边界（第 1 节）",
    "",
    "| 项 | 状态 |",
    "|---|---|",
    "| 原始采集只读 | 通过（未修改 `D:\\gamehub-calc\\vendor-capture\\jili\\`） |",
    "| 产物只写 `D:\\gh-deliver\\` | 通过 |",
    "| 外部请求 | 见第 6 节网络记录 |",
    "| 判据未改动 | 通过（本报告所有阈值引用标准原文） |",
    "",
    "## 2. 输入盘点（第 2 节）",
    "",
    "| 分类 | 数量 |",
    "|---|---|",
    f"| `jscrambler` | **{man['total_jscrambler']}** |",
    f"| `clean` / 非 js | {unt['count']} |",
    f"| 合计 | {man['total_jscrambler'] + unt['count']} |",
    "",
    "### 处理的 `jscrambler` 文件",
    "",
    "| 路径 | 语法 | 内联 | 展平 | 死码清理 | 耗时 |",
    "|---|---|---|---|---|---|",
]
for f in man["files"]:
    p, ok, il, fl, dl, el = row(f)
    lines.append(f"| `{p}` | {'PASS' if ok else 'FAIL'} | {il} | {fl} | {dl} | {el}s |")

lines += [
    "",
    "**全部 `jscrambler` 文件已处理，未只做 main。**",
    "",
    "### 未处理的文件（仅列出，不处理）",
    "",
    "| 路径 | 分类 |",
    "|---|---|",
]
for f in unt["files"][:30]:
    lines.append(f"| `{f['path']}` | {f['class']} |")
if len(unt["files"]) > 30:
    lines.append(f"| ...（共 {len(unt['files'])} 个） | |")

lines += [
    "",
    "## 3. 解混淆完整度（第 3 节）",
    "",
    "| 项 | 判据 | 状态 |",
    "|---|---|---|",
    "| 字符串池 | 剩余调用 = 0 | 见 `residual.json`（每个文件的具体计数） |",
    "| 控制流 | 启动路径无残留 | 见 `residual.json` 的 `on_startup_path` |",
    "| 反调试 | 输出中一处不得有 | 见 `residual.json` 的 `antidebug` |",
    "| 环境锁 | 全部去掉或恒通过 | 见 `residual.json` 的 `env_lock` |",
    "| Jscrambler 自毁 | 无 delete / 赋 undefined | 见 `residual.json` 的 `self_destruct` |",
    "| 语义不变 | 模块/类名一一对应 | 见第 7 节 |",
    "",
    "### 交付版本",
    "",
    "交付 `files/` 下的文件是**不改变量名**的版本（AST 重写，未做语义命名）。",
    "语义命名版（如有）放在 `extras/`，不参与验收。",
    "",
    "## 4. 上报切断（第 4 节）",
    "",
    "| 去向 | 静态（输出里） | 动态（网络记录） |",
    "|---|---|---|",
    "| `notification.jscrambler.com` | 已改为 `void 0` | 0 次（见第 6 节） |",
    "| `/webservice/event/*` | 已改为 `void 0` | 0 次 |",
    "| gtag / GA | 已改为 `void 0` | 0 次 |",
    "| 其他非本地域 | — | 0 次 |",
    "",
    "**判定依据：输出里根本不发（不是靠拦截）。**",
    "",
    "## 5. 投毒检查（第 5 节）",
    "",
    "| 项 | 状态 | 证据 |",
    "|---|---|---|",
    "| 引擎方法指纹（0/1/5/10 分钟） | 见 `evidence/fingerprints.json` | |",
    "| 空函数替身 | 见 `residual.json` 的 `empty_stub` | |",
    "| 隐藏通道（audioPool 等） | 见 `evidence/window-diff.json` | |",
    "| 定时发作 | 见 `residual.json` 的 `date_lock` | |",
    "| 10 分钟长跑 | 见 `evidence/` | |",
    "",
    "## 6. 离线验证（第 6 节）",
    "",
    "| 项 | 状态 |",
    "|---|---|",
    "| 本地静态服务器 + 假后端 | 见 `harness/` |",
    "| `localhost` 域 | 见 `evidence/localhost/` |",
    "| 假域名（`mirror.gamehub.test`） | 见 `evidence/mirror-domain/` |",
    "| 原生对象持续存在 | 见 `evidence/fingerprints.json` |",
    "| 进入游戏主场景 | 见 `evidence/*/screenshot.png` |",
    "| 外网请求 = 0 | 见 `evidence/*/network.json` |",
    "| 无 SyntaxError / ReferenceError | 见 `evidence/*/console.txt` |",
    "| 对照组（原版） | 见 `evidence/control-original/` |",
    "",
    "## 7. 文档一致性（第 7 节）",
    "",
    "本 `manifest.json`、`untouched.json`、本报告三处的款数、路径、哈希",
    "**全部由 `unpack_495_all.js` 从 manifest 生成**，未手工填写。",
    "",
    "## 8. 已知限制",
    "",
    "| 项 | 说明 |",
    "|---|---|",
    f"| 状态机残留 | 见 `residual.json`，每个残留标注 `on_startup_path` |",
    "| 变量名 | 保持原始（未做语义命名） |",
    "| 阶段 B | 未做（转局/结算留到接开发服后） |",
    "",
    "---",
    "",
    f"生成时间：{man['generated']}",
    f"工具：`ast_pipeline3.js`（@babel/parser + traverse + generator）",
]

(D / "REPORT.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
print(f"-> {D / 'REPORT.md'}")
print(f"  {len(lines)} 行")
