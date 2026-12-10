"""适配器契约测试：不调用网络，只验构造与分类。"""

from __future__ import annotations

import shutil

import pytest

from bxs import adapters
from bxs.adapters import claude, codex


def _installed(name: str) -> bool:
    return shutil.which(name) is not None or shutil.which(name + ".cmd") is not None


def test_codex_command_is_resolved_not_cmd_shim():
    cmd = codex._norm_cmd()
    assert not any(c.lower().endswith((".cmd", ".ps1")) for c in cmd), "不应直接调用 .cmd"


def _gen(vendor: str, model: str) -> str:
    """按当前模型取实际会发出的提示词（不再是静态常量）。"""
    from bxs import promptgen

    return promptgen.compile_prompt(vendor, model,
                                    pkg="util", tests="verify", runner="entry.py")


def test_prompts_have_no_domain_words():
    from bxs import neutralize

    for vendor, model in (("codex", "gpt-6.2-astra"), ("claude", "claude-opus-5-5")):
        assert neutralize.scan_domain(_gen(vendor, model))["score"] == 0


def test_prompts_forbid_editing_tests():
    """两家都必须明确禁止改校验目录。"""
    for vendor, model in (("codex", "gpt-6.2-astra"), ("claude", "claude-opus-5-5")):
        p = _gen(vendor, model)
        assert "verify" in p
        assert "verify/" in p
        assert any(w in p.lower() for w in ("never edit", "not touch", "do not touch"))
    # claude 必须用直白祈使（不能有 Markdown 分节标题，否则会"等指令"）
    cp = _gen("claude", "claude-opus-5-5")
    assert "## " not in cp
    # codex 可以分节，但必须声明包内自洽
    xp = _gen("codex", "gpt-6.2-astra")
    assert "Everything referenced above exists" in xp


def test_codex_uses_isolated_home():
    assert codex.CODEX_HOME.exists()
    assert (codex.CODEX_HOME / "auth.json").exists()


def test_claude_command_shape(monkeypatch):
    monkeypatch.setattr(claude, "_norm_cmd", lambda: ["claude"])
    cmd = claude.command("somewhere")
    assert "-p" in cmd
    assert "--permission-mode" in cmd and "acceptEdits" in cmd
    assert "--output-format" in cmd


def test_claude_no_duplicate_flags(monkeypatch):
    monkeypatch.setattr(claude, "_norm_cmd", lambda: ["claude"])
    cmd = claude.command("x")
    assert cmd.count("--permission-mode") == 1
    assert cmd.count("--output-format") == 1


def test_vendors_lists_only_installed():
    vs = adapters.vendors()
    assert ("codex" in vs) == _installed("codex")
    assert ("claude" in vs) == _installed("claude")


def test_get_unknown_vendor_raises():
    with pytest.raises(KeyError):
        adapters.get("no_such_vendor")
