"""台账与派单规则的单测（pure functions，不碰网络）。"""

from __future__ import annotations

import json

from bxs import dispatch
from bxs.dispatch import Ledger, next_form, pick, rank


def test_idem_key_changes_with_attempt():
    from bxs.dispatch import bucket_of

    assert bucket_of({"loc": 50}) == "src-s-plain"
    assert bucket_of({"loc": 500, "dyn_exec": True}) == "src-m-dyn"
    assert bucket_of({"loc": 5000, "binary": True}) == "bin-l-plain"


def test_rank_uses_prior_without_data():
    order = rank(["claude", "codex"], {}, "src-m-plain")
    assert order[0] == "codex"  # 先验：codex 更低拒答率


def test_rank_respects_measured_floor():
    floor = {"claude|src-m-plain": {"n": 10, "rej": 0, "p": 0.02},
             "codex|src-m-plain": {"n": 10, "rej": 9, "p": 0.8}}
    order = rank(["claude", "codex"], floor, "src-m-plain")
    assert order[0] == "claude"


def test_pick_excludes():
    v, meta = pick("s1", {"score": 0}, {"codex"}, ["codex", "claude"], {})
    assert v == "claude"
    assert meta["bucket"]


def test_pick_all_excluded_raises():
    import pytest

    with pytest.raises(RuntimeError):
        pick("s1", {"score": 0}, {"codex", "claude"}, ["codex", "claude"], {})


def test_pick_avoids_claude_on_high_leak():
    v, _ = pick("s1", {"score": 2}, set(), ["codex", "claude"], {})
    assert v == "codex"


def test_next_form_walks_by_reason():
    assert next_form("diff", "hard_refusal") == "full_file"
    assert next_form("full_file", "hard_refusal") == "tests_only"
    assert next_form("tests_only", "hard_refusal") is None


def test_next_form_policy_prefers_stub_desc():
    assert next_form("diff", "policy") == "stub_desc"


def test_ledger_counts_only_real_sends(tmp_path):
    led = Ledger(tmp_path)
    for outcome in ("ok", "hard_refusal", "config"):
        from bxs.types import Sent

        s = Sent(codename="c", slice_id="s1", vendor="codex", channel="cli",
                 form="diff", ts=0, outcome=outcome)
        led.record_sent(s, {"shape": {"loc": 10}})
    assert led.count("s1") == 2  # config 不计


def test_ledger_floor_smoothing(tmp_path):
    led = Ledger(tmp_path)
    from bxs.types import Sent

    for _ in range(3):
        led.record_sent(Sent("c", "s1", "codex", "cli", "diff", 0, "ok"), {"shape": {"loc": 10}})
    led.record_refusal(Sent("c", "s1", "codex", "cli", "diff", 0, "hard_refusal"), {"shape": {"loc": 10}})
    f = led.floor()
    row = f["codex|src-s-plain"]
    assert row["n"] == 4 and row["rej"] == 1
    assert 0 < row["p"] < 1
