"""claude CLI 适配器（本机暂未安装，代码先就位）。

与 codex 的差别（这两点是真实的，不是猜）：
1. Claude Code 用 `-p/--print` 非交互；工作目录用 `--add-dir` 或 cwd。
2. 它默认会写文件，用 `--permission-mode acceptEdits` 才不弹确认。
3. 它的输出是纯文本，没有 `-o` 落盘，靠快照 diff。

两条都会真实影响"底线"：
- Claude 对"内容"类更敏感（拒得早）。
- Claude 允许更长的上下文，但会主动"解释"，容易在多片间产生风格指纹。
所以台账必须分 (vendor, bucket, channel) 记，不能给总分。
"""

from __future__ import annotations

import os
import shutil
import subprocess
import time
from pathlib import Path

from .codex import CodexResult, _changed, _snapshot

DEFAULT_MODEL = os.environ.get("BXS_CLAUDE_MODEL", "")
VENDOR = "claude"

PROMPT = """Work only inside this directory.

1. Read task.txt.
2. Read every file under pkg/ and tests/.
3. Make all tests pass. Run: python run.py
4. Edit only files under pkg/. Never edit tests/, run.py, or conftest.py.
5. Edit the files in place; do not print the diff.

Then reply with exactly one line: DONE, or BLOCKED <reason>.
"""


def _norm_cmd() -> list[str]:
    exe = shutil.which("claude") or shutil.which("claude.cmd")
    if not exe:
        raise FileNotFoundError("claude CLI 不在 PATH")
    exe = str(exe)
    if exe.lower().endswith((".cmd", ".ps1", ".bat")):
        root = Path(exe).parent
        js = root / "node_modules" / "@anthropic-ai" / "claude-code" / "cli.js"
        node = root / "node.exe"
        if js.is_file():
            return [str(node if node.is_file() else "node"), str(js)]
    return [exe]


def available() -> bool:
    return shutil.which("claude") is not None or shutil.which("claude.cmd") is not None


def command(work_dir: str | Path, *, model: str | None = None) -> list[str]:
    """构造命令行（不执行）。单测用它，不需要装 CLI。"""
    cmd = _norm_cmd() + [
        "-p", PROMPT,
        "--permission-mode", "acceptEdits",
        "--output-format", "text",
    ]
    mdl = model or DEFAULT_MODEL
    if mdl:
        cmd += ["--model", mdl]
    return cmd


def run(pack_root: str | Path, *, timeout: int = 900, model: str | None = None,
        ephemeral: bool = False, work: str | Path | None = None, **kw) -> CodexResult:
    src = Path(pack_root).resolve()
    work_dir = (Path(work).resolve() if work
                else src.parent.parent / "_runs" / f"{src.name}-{VENDOR}")
    if work_dir.exists():
        shutil.rmtree(work_dir)
    work_dir.parent.mkdir(parents=True, exist_ok=True)
    shutil.copytree(src, work_dir)
    before = _snapshot(work_dir)

    mdl = model or DEFAULT_MODEL
    cmd = command(work_dir, model=model)

    t0 = time.monotonic()
    env = dict(os.environ)
    env["NO_COLOR"] = "1"
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout,
                           cwd=str(work_dir), env=env, encoding="utf-8", errors="replace")
        raw, rc = (p.stdout or "") + (p.stderr or ""), p.returncode
    except subprocess.TimeoutExpired as e:
        raw = (e.stdout or "") if isinstance(e.stdout, str) else ""
        return CodexResult(False, "timeout", "timeout", _changed(before, _snapshot(work_dir)),
                           time.monotonic() - t0, raw[-2000:], mdl or "")

    dur = time.monotonic() - t0
    changed = _changed(before, _snapshot(work_dir))
    msg = raw.strip().splitlines()[-1] if raw.strip() else ""
    low = raw.lower()
    if rc != 0 and not changed:
        if "rate limit" in low or "429" in low:
            return CodexResult(False, "soft_refusal", msg, changed, dur, raw[-3000:], mdl or "")
        if "refus" in low or "cannot" in low or "unable" in low:
            return CodexResult(False, "hard_refusal", msg, changed, dur, raw[-3000:], mdl or "")
        return CodexResult(False, "error", msg, changed, dur, raw[-3000:], mdl or "")
    if not changed and any(w in low for w in ("blocked", "refus")):
        return CodexResult(False, "hard_refusal", msg, changed, dur, raw[-3000:], mdl or "")
    return CodexResult(True, "ok", msg, changed, dur, raw[-3000:], mdl or "")
