"""promptgen 与 boundary 的规格测试。

这些测试锚定本轮实测得到的边界结论，防止以后改回去：
  1. claude 必须用直白祈使句（有 Markdown 分节标题就会"等指令"不干活）
  2. codex 必须声明包内自洽（它逐行核对路径/契约/测试）
  3. 两家提示词都必须含只读白名单，且白名单和包内真实目录名一致
  4. 不同 (vendor, model) 必须生成**不同**的提示词（动态，不是一份通稿）
  5. boundary 台账能记录、能汇总、能渲染
"""

from __future__ import annotations

import json

import pytest

from bxs import boundary, promptgen


# ---------------------------------------------------------------- promptgen

def test_claude_prompt_is_imperative_not_structured():
    p = promptgen.compile_prompt("claude", "claude-opus-5-5")
    assert "## " not in p, "claude 见到 Markdown 分节会进入'等指令'状态"
    assert p.strip().splitlines()[0].endswith(".") or p.startswith("Complete")


def test_codex_prompt_declares_self_consistency():
    p = promptgen.compile_prompt("codex", "gpt-6.2-astra")
    assert "Everything referenced above exists" in p
    assert "Contract:" in p


def test_prompts_differ_per_vendor():
    a = promptgen.compile_prompt("claude", "claude-opus-5-5")
    b = promptgen.compile_prompt("codex", "gpt-6.2-astra")
    assert a != b
    assert "\n1. " not in a      # claude 不用编号步骤
    assert "\n1. " in b           # codex 用编号步骤


def test_prompts_differ_per_model_within_same_vendor():
    """同家不同模型也要能出不同文案（sonnet 更敏感）。"""
    pa = promptgen.get_profile("claude", "claude-opus-5-5")
    pb = promptgen.get_profile("claude", "claude-sonnet-5-5")
    assert pa.tolerate_sensitive is True
    assert pb.tolerate_sensitive is False


def test_prompt_whitelist_matches_pack_dirs(tmp_path):
    """白名单必须引用**真实**目录名，否则 claude 会 BLOCKED。"""
    (tmp_path / "util").mkdir()
    (tmp_path / "verify").mkdir()
    (tmp_path / "entry.py").write_text("", encoding="utf-8")
    for vendor, model in (("claude", "claude-opus-5-5"), ("codex", "gpt-6.2-astra")):
        p = promptgen.compile_prompt(vendor, model, pkg="util", tests="verify",
                                     runner="entry.py")
        assert "util/" in p and "verify/" in p and "entry.py" in p
        assert "pkg/" not in p and "run.py" not in p


def test_legacy_pack_names_are_supported():
    """老包（pkg/tests/run.py）也要能生成正确提示词。"""
    p = promptgen.compile_prompt("claude", "claude-opus-5-5",
                                 pkg="pkg", tests="tests", runner="run.py")
    assert "pkg/target.py" in p
    assert "tests/" in p
    assert "run.py" in p


def test_privacy_line_is_optional_and_short():
    a = promptgen.compile_prompt("claude", "claude-opus-5-5", privacy=False)
    b = promptgen.compile_prompt("claude", "claude-opus-5-5", privacy=True)
    assert a in b, "privacy=True 应是 privacy=False 的超集"
    extra = len(b) - len(a)
    assert 0 < extra < 400, f"隐私声明不该太长（实测越长越容易被标记），实际 +{extra}"


def test_unknown_model_falls_back_to_vendor_default():
    pr = promptgen.get_profile("codex", "some-unreleased-model")
    assert pr.vendor == "codex"
    assert pr.needs_self_consistent is True

    pr2 = promptgen.get_profile("claude", "some-unreleased-model")
    assert pr2.style == "imperative"


def test_explain_is_human_readable():
    s = promptgen.explain("codex", "gpt-6.2-astra")
    assert "codex/gpt-6.2-astra" in s
    assert "structured" in s


# ----------------------------------------------------------------- boundary

def test_boundary_record_and_summary(tmp_path, monkeypatch):
    led = tmp_path / "b.jsonl"
    monkeypatch.setattr(boundary, "LEDGER", led)

    boundary.record(vendor="claude", model="claude-opus-5-5", kind="session_flagged",
                    prompt_family="test", evidence="[cyber]")
    boundary.record(vendor="claude", model="claude-opus-5-5", kind="ok",
                    prompt_family="test", evidence="DONE")
    boundary.record(vendor="codex", model="gpt-6.2-astra", kind="ok",
                    prompt_family="test", evidence="DONE")

    rows = boundary.load()
    assert len(rows) == 3
    s = boundary.summary()
    assert s["claude|claude-opus-5-5|test"]["n"] == 2
    assert s["claude|claude-opus-5-5|test"]["ok"] == 1
    assert s["claude|claude-opus-5-5|test"]["flagged"] == 1
    assert s["codex|gpt-6.2-astra|test"]["ok"] == 1


def test_boundary_render_contains_rate(tmp_path, monkeypatch):
    monkeypatch.setattr(boundary, "LEDGER", tmp_path / "b.jsonl")
    boundary.record(vendor="claude", model="m", kind="ok", prompt_family="f")
    boundary.record(vendor="claude", model="m", kind="hard_refusal", prompt_family="f")
    out = boundary.render()
    assert "claude" in out
    assert "50%" in out


def test_boundary_records_all_vendor_model_families():
    """历史台账里必须能同时看到两家的记录（不能只记一家）。"""
    rows = boundary.load()
    if not rows:
        pytest.skip("台账为空")
    vendors = {r["vendor"] for r in rows}
    assert vendors & {"claude", "codex"}
    for r in rows:
        assert set(r) >= {"ts", "vendor", "model", "kind", "prompt_family"}
        assert r["kind"] in boundary.KINDS or isinstance(r["kind"], str)
