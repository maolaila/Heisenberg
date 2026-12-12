# calc 环境注意事项（2026-12-12 重启后）

## 已知故障

| 现象 | 原因 | 绕过 |
|---|---|---|
| `powershell -Command echo` 卡 15 分钟 | 重启后 PowerShell 启动异常 | **全部改走 cmd** |
| `remote.py run/bg` 超时 | 它内部用 `push_text` → PowerShell | 用 `.bat` + `start` |
| `start /b` 起的进程随 ssh 死 | `/b` 不脱离会话 | 用 `start "名字" /min cmd /c ...` |
| bat 里中文路径失败 | cmd 代码页 | 脚本移到无中文路径，路径加引号 |

## 起后台任务的标准姿势

**唯一可靠：`schtasks`**

```bat
@echo off
schtasks /delete /tn bxs_任务名 /f >nul 2>&1
schtasks /create /tn bxs_任务名 /tr "cmd /c cd /d D:\work-jobs\bxs\code && python -u script.py > D:\work-jobs\bxs\logs\x.log 2>&1" /sc once /st 00:00 /f
schtasks /run /tn bxs_任务名
```

查状态：

```sh
ssh calc "schtasks /query /tn bxs_任务名 /v /fo list"
```

Last Result 含义：
- `267009` (0x41301) = 正在运行
- `0` = 已完成

**不要用**：
- `start /b`（随 ssh 死）
- `start /min cmd /c ... > log`（重定向被外层吞掉）
- `Invoke-CimMethod`（依赖 PowerShell）
- `remote.py bg`（同样依赖 PS）

## 监控

```sh
ssh calc "type D:\work-jobs\bxs\logs\x.log"
ssh calc "tasklist | findstr python"
```

## 仍然可用的

- `ssh calc "cmd"` 直连
- `scp`
- `node`
- `python`
- `dir` / `tasklist` / `taskkill`

## 已清理

- PID 11388 / 6688（旧 HF 下载 worker）
