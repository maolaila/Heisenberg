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


def test_prompts_have_no_domain_words():
    from bxs import neutralize

    assert neutralize.scan_domain(codex.PROMPT)["score"] == 0
    assert neutralize.scan_domain(claude.PROMPT)["score"] == 0


def test_prompts_forbid_editing_tests():
    for p in (codex.PROMPT, claude.PROMPT):
        low = p.lower().replace("never ", "not ")
        assert "not edit tests" in low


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
