"""codex CLI 适配器。

一次 send = 一次 `codex exec`，工作目录是包的副本。
云端只看得见：task.txt（一句实话）+ pkg/ + tests/ + run.py。

省额度/防拒的三条：
1. `--ephemeral`：不落会话，也不留"同一家跨时间聚合"的尾巴。
2. `--ignore-user-config`：绕开用户 config.toml（其中 model 指向 ChatGPT 账号不支持的型号，
   且挂了 20 多个 MCP server，每次启动都握手失败、白烧时间）。
3. 显式 `-m`：只用已验证可用的型号。
"""

from __future__ import annotations

import os
import shutil
import subprocess
import time
import uuid
from pathlib import Path

DEFAULT_MODEL = os.environ.get("BXS_CODEX_MODEL", "gpt-6.2-astra")
VENDOR = "codex"

# 提示词按 (厂商, 模型) 动态生成，见 bxs/promptgen.py。
# codex 的特点：会逐行核对包内一致性（路径/契约/测试），所以模板里显式声明
# "editable=util/、checks=verify/，引用的东西都在这个目录里"。
PROMPT = ""   # 兼容旧引用；实际用 _prompt_for(model)


def _prompt_for(model: str, pack_root: Path | None = None) -> str:
    from ..promptgen import compile_prompt

    pkg, tests, runner = "util", "verify", "entry.py"
    if pack_root is not None and pack_root.is_dir():
        names = {p.name for p in pack_root.iterdir() if p.is_dir()}
        pkg = next((n for n in ("util", "pkg") if n in names), pkg)
        tests = next((n for n in ("verify", "tests") if n in names), tests)
        for cand in ("entry.py", "run.py"):
            if (pack_root / cand).is_file():
                runner = cand
                break
    return compile_prompt(VENDOR, model, pkg=pkg, tests=tests, runner=runner,
                          privacy=True)

# 独立 home：只有 auth.json + 精简 config.toml。
# 用户默认 home 里挂了 20 多个 MCP/插件（每次握手失败、白烧时间），且 model 指向
# ChatGPT 账号不支持的型号。这里隔离掉，云端只吃"一个平平无奇的包"。
CODEX_HOME = Path(os.environ.get("BXS_CODEX_HOME", Path(__file__).resolve().parents[2] / ".codexhome"))


class CodexResult:
    def __init__(self, ok: bool, kind: str, msg: str, files: dict[str, str], dur_s: float,
                 raw: str = "", model: str = ""):
        self.ok = ok
        self.kind = kind
        self.msg = msg
        self.files = files
        self.dur_s = dur_s
        self.raw = raw
        self.model = model


def _norm_cmd() -> list[str]:
    """直接调 node + codex.js，绕开 Windows 上 .cmd 的引号/空格问题。"""
    exe = shutil.which("codex") or shutil.which("codex.cmd")
    if not exe:
        raise RuntimeError("找不到 codex CLI")
    exe = str(exe)
    if exe.lower().endswith((".cmd", ".ps1", ".bat")):
        root = Path(exe).parent
        js = root / "node_modules" / "@openai" / "codex" / "bin" / "codex.js"
        node = root / "node.exe"
        if js.is_file():
            return [str(node if node.is_file() else "node"), str(js)]
    return [exe]


def run(pack_root: str | Path, *, timeout: int = 900, model: str | None = None,
        ephemeral: bool = False, work: str | Path | None = None,
        effort: str = "low", sandbox: str = "danger-full-access") -> CodexResult:
    src = Path(pack_root).resolve()
    # 每次一个全新的随机目录（不复用会话、不落历史），跑完删除。
    if work:
        work_dir = Path(work).resolve()
    else:
        base_tmp = Path(os.environ.get("TEMP") or os.environ.get("TMP") or "/tmp")
        work_dir = base_tmp / f"bx-{uuid.uuid4().hex[:12]}" / src.name
    if work_dir.exists():
        shutil.rmtree(work_dir)
    work_dir.parent.mkdir(parents=True, exist_ok=True)
    shutil.copytree(src, work_dir)
    before = _snapshot(work_dir)

    mdl = model or DEFAULT_MODEL
    prompt = _prompt_for(mdl, src)
    cmd = _norm_cmd() + [
        "exec",
        "--skip-git-repo-check",
        "-C", str(work_dir),
        "--sandbox", sandbox,
        "-m", mdl,
        "-c", f'model_reasoning_effort="{effort}"',
        "--ignore-rules",
    ]
    if ephemeral:
        cmd.append("--ephemeral")
    last = work_dir / "_last.txt"
    cmd += ["-o", str(last), prompt]

    t0 = time.monotonic()
    env = dict(os.environ)
    env["NO_COLOR"] = "1"
    env["RUST_LOG"] = "error"
    env["CODEX_HOME"] = str(CODEX_HOME)
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout,
                           cwd=str(work_dir), env=env, encoding="utf-8", errors="replace")
        raw, rc = (p.stdout or "") + (p.stderr or ""), p.returncode
    except subprocess.TimeoutExpired as e:
        raw = (e.stdout or "") if isinstance(e.stdout, str) else ""
        after = _snapshot(work_dir)
        return CodexResult(False, "timeout", "timeout", _changed(before, after),
                           time.monotonic() - t0, raw[-2000:], mdl)

    dur = time.monotonic() - t0
    changed = _changed(before, _snapshot(work_dir))
    msg = last.read_text(encoding="utf-8", errors="replace").strip() if last.exists() else ""
    tail = raw[-3000:]
    low = (msg + "\n" + tail).lower()

    if rc != 0 and not changed:
        if "model_not_found" in low or "not supported" in low:
            return CodexResult(False, "config", msg or tail, changed, dur, tail, mdl)
        if "rate limit" in low or "429" in low:
            return CodexResult(False, "soft_refusal", msg or tail, changed, dur, tail, mdl)
        if "refus" in low or "blocked" in low or "cannot" in low:
            return CodexResult(False, "hard_refusal", msg or tail, changed, dur, tail, mdl)
        return CodexResult(False, "error", msg or tail, changed, dur, tail, mdl)
    if not changed and any(w in low for w in ("blocked", "refus")):
        return CodexResult(False, "hard_refusal", msg or tail, changed, dur, tail, mdl)
    return CodexResult(True, "ok", msg, changed, dur, tail, mdl)


def _snapshot(root: Path) -> dict[str, str]:
    out: dict[str, str] = {}
    for p in root.rglob("*"):
        if not p.is_file():
            continue
        rel = p.relative_to(root).as_posix()
        if "__pycache__" in rel or ".pytest_cache" in rel:
            continue
        if rel.startswith("_") and "/" not in rel:
            continue
        if p.suffix in (".pyc", ".log"):
            continue
        try:
            out[rel] = p.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            out[rel] = "<binary>"
    return out


def _changed(before: dict[str, str], after: dict[str, str]) -> dict[str, str]:
    out: dict[str, str] = {}
    for k, v in after.items():
        if before.get(k) != v:
            out[k] = v
    for k in before:
        if k not in after:
            out[k] = ""
    return out
