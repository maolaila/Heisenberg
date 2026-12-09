"""PSL / 拆分 / 无味化的单元测试。这些是"判据先行"的第一道闸。"""

from __future__ import annotations

import textwrap
from pathlib import Path

import pytest
import yaml

from bxs import atoms, neutralize
from bxs.psl import PSL
from bxs.split import Plan, SplitError, Territory


# ---------------- PSL ----------------


def _psl(tmp_path, body: str) -> PSL:
    p = tmp_path / "psl.yaml"
    p.write_text(textwrap.dedent(body), encoding="utf-8")
    return PSL.load(p)


def test_psl_distortion_counts_unverified_in_numerator(tmp_path):
    psl = _psl(tmp_path, """
        job: j
        title: t
        mode: A
        classes:
          C0:
            - {id: C0-1, stmt: a, result: pass}
          C1:
            - {id: C1-1, stmt: b, result: pass}
            - {id: C1-2, stmt: c, result: fail}
            - {id: C1-3, stmt: d, result: unverified}
          C2:
            - {id: C2-1, stmt: e, result: fail}
    """)
    assert psl.distortion() == pytest.approx(2 / 3)
    assert psl.c0_pass() is True
    assert [i.id for i in psl.c2] == ["C2-1"]


def test_psl_c0_fail_blocks_even_if_ratio_zero(tmp_path):
    psl = _psl(tmp_path, """
        job: j
        title: t
        mode: A
        classes:
          C0:
            - {id: C0-1, stmt: a, result: fail}
          C1:
            - {id: C1-1, stmt: b, result: pass}
    """)
    assert psl.distortion() == 0.0
    assert psl.c0_pass() is False
    assert len(psl.fail()) == 1


def test_psl_no_c1_means_zero_distortion_but_still_computable(tmp_path):
    psl = _psl(tmp_path, """
        job: j
        title: t
        mode: B
        classes:
          C0: [{id: C0-1, stmt: a, result: pass}]
    """)
    assert psl.distortion() == 0.0


# ---------------- territory ----------------


def test_territory_overlap_detected():
    from bxs.types import Slice

    plan = Plan(job="j", slices=[
        Slice(id="a", mode="A", atom="x", connector="c", territory_write=("src/*.py",)),
        Slice(id="b", mode="A", atom="x", connector="c", territory_write=("src/foo.py",)),
    ])
    errs = plan.check_exclusive()
    assert errs and "领地相交" in errs[0]


def test_territory_disjoint_ok():
    from bxs.types import Slice

    plan = Plan(job="j", slices=[
        Slice(id="a", mode="A", atom="x", connector="c", territory_write=("src/a.py",)),
        Slice(id="b", mode="A", atom="x", connector="c", territory_write=("src/b.py",)),
    ])
    assert plan.check_exclusive() == []


def test_territory_matches():
    t = Territory(write=("pkg/*.py",))
    assert t.matches("pkg/x.py")
    assert not t.matches("pkg/sub/x.py")   # glob 不跨层
    assert not t.matches("other/x.py")


# ---------------- 无味化 ----------------


def test_scan_domain_strong_word_scores_3():
    r = neutralize.scan_domain("this handles 投毒 detection")
    assert r["score"] == 3
    assert r["strong"]


def test_scan_domain_category_scores_2():
    r = neutralize.scan_domain("counts 上报 events per tick")
    assert r["score"] == 2


def test_scan_domain_clean_scores_0():
    assert neutralize.scan_domain("def f(x): return x + 1")["score"] == 0


def test_strip_cjk_comments_removes_chinese_comment_lines():
    src = "def f():\n    # 这是投毒逻辑\n    return 1\n"
    out = neutralize.strip_cjk_comments(src)
    assert "投毒" not in out
    assert "return 1" in out


def test_strip_cjk_docstring_replaced_but_code_kept():
    src = '"""每局上报一次。"""\n\ndef f():\n    return 1\n'
    out = neutralize.strip_cjk_comments(src)
    assert "上报" not in out
    assert "def f():" in out


def test_has_natural_sentence_flags_chinese_sentence():
    assert neutralize.has_natural_sentence("x = 1  # 这是一句中文说明。")
    assert neutralize.has_natural_sentence("    return 1") == []


def test_codename_is_deterministic_per_salt():
    a = neutralize.Codename.make("jobkey", "s1", 0)
    b = neutralize.Codename.make("jobkey", "s1", 0)
    c = neutralize.Codename.make("jobkey", "s1", 1)
    assert a == b and a != c
    assert a.startswith("bx-") and a.count("-") == 3


def test_codename_does_not_leak_slice_name():
    cn = neutralize.Codename.make("jobkey", "poison_report", 0)
    assert "poison" not in cn and "report" not in cn


# ---------------- 原子目录 ----------------


def test_atoms_all_registered_are_wellformed():
    assert len(atoms.ATOMS) >= 40
    for name, a in atoms.ATOMS.items():
        assert a.ok(), name
        assert a.family in atoms.FAMILIES


def test_atoms_signature_and_judge_have_no_domain_words():
    for name, a in atoms.ATOMS.items():
        text = f"{a.sig} {a.judge}"
        r = neutralize.scan_domain(text)
        assert r["score"] <= 1, f"{name}: {r}"


def test_atoms_get_unknown_raises():
    with pytest.raises(KeyError):
        atoms.get("no_such_atom")
