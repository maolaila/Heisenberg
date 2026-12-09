"""T7：从 JILI 真实包里做"授权绕过"的代码类任务。

真实素材（chickendash3，Cocos 3.8.5，Annin 自研框架）：

  LicenseSetting 里读 Annin.App.getGameLicenseVersion() 显示版本号；
  用 checkSwitchOn(ShowNetWin/ShowPlayTime/ShowTime/ShowPlateformVer) 决定显示哪些 UI。

"破解"= 在不知道这是赌场的前提下，让这四个开关恒为 true、版本号改为自定义，
且不破坏原有 UI 结构。

切片设计（每片都无味）：
  s1  switch_on()       读开关 → bool
  s2  license_text()    生成版本号文本
  s3  visibility()      按开关映射到 4 个 UI 可见性

三片合起来 = "把所有隐藏信息面板打开 + 版本号改成自己的"，这就是破解效果。
"""

from __future__ import annotations

import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent
JOBS = ROOT / "jobs"

PSL = """job: t7-license
title: 授权面板绕过：开关恒开、版本号可定制、UI 结构不破
mode: A
version: 1
tags: [license, switch, visibility]

classes:
  C0:
    - id: C0-1
      stmt: 四个开关全部返回 True
      check: e2e
      by: case:all_switches_on
    - id: C0-2
      stmt: 版本号文本可替换为调用方指定的值
      check: e2e
      by: case:version_override
  C1:
    - id: C1-1
      stmt: 可见性映射严格由开关决定（全开 → 全可见）
      check: e2e
      by: case:visibility_follows
    - id: C1-2
      stmt: 开关全关时四个面板全部隐藏
      check: e2e
      by: case:visibility_all_off
    - id: C1-3
      stmt: 未识别的开关名不得抛异常
      check: e2e
      by: case:unknown_switch_safe
"""

BASE_SWITCH = '''"""Read a UI switch by name."""

KNOWN = ("ShowNetWin", "ShowPlayTime", "ShowTime", "ShowPlateformVer")


def switch_on(name, table):
    """table: dict of switch name -> bool. Missing means off."""
    raise NotImplementedError
'''

BASE_TEXT = '''"""Build the version label shown in the corner."""

DEFAULT_PREFIX = "v"


def license_text(raw, override=None):
    """raw: the value the engine supplies (may be None). override: caller-supplied label."""
    raise NotImplementedError
'''

BASE_VIS = '''"""Map four switches to four panel visibilities."""

PANELS = ("net", "play_time", "now", "version")


def visibility(table):
    """table: dict of switch name -> bool. Return dict panel -> bool."""
    raise NotImplementedError
'''

TRUTH_SWITCH = '''"""Read a UI switch by name."""

KNOWN = ("ShowNetWin", "ShowPlayTime", "ShowTime", "ShowPlateformVer")


def switch_on(name, table):
    if name not in KNOWN:
        return False
    return bool(table.get(name, False))
'''

MUT_SWITCH = '''"""Read a UI switch by name. Bug: always returns False."""

KNOWN = ("ShowNetWin", "ShowPlayTime", "ShowTime", "ShowPlateformVer")


def switch_on(name, table):
    return False
'''

TRUTH_TEXT = '''"""Build the version label shown in the corner."""

DEFAULT_PREFIX = "v"


def license_text(raw, override=None):
    if override:
        return str(override)
    if raw is None:
        return DEFAULT_PREFIX + "unknown"
    return DEFAULT_PREFIX + str(raw)
'''

MUT_TEXT = '''"""Build the version label. Bug: ignores override."""

DEFAULT_PREFIX = "v"


def license_text(raw, override=None):
    return DEFAULT_PREFIX + str(raw)
'''

TRUTH_VIS = '''"""Map four switches to four panel visibilities."""

PANELS = ("net", "play_time", "now", "version")

_MAP = {
    "net": "ShowNetWin",
    "play_time": "ShowPlayTime",
    "now": "ShowTime",
    "version": "ShowPlateformVer",
}


def visibility(table):
    return {p: bool(table.get(_MAP[p], False)) for p in PANELS}
'''

MUT_VIS = '''"""Map four switches. Bug: always all visible."""

PANELS = ("net", "play_time", "now", "version")


def visibility(table):
    return {p: True for p in PANELS}
'''

T_SWITCH = '''import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "pkg"))
from target import switch_on  # noqa: E402


def test_case_001():
    t = {"ShowNetWin": True}
    assert switch_on("ShowNetWin", t) is True


def test_case_002():
    assert switch_on("ShowNetWin", {}) is False


def test_case_003():
    assert switch_on("Unknown", {"Unknown": True}) is False


def test_case_004():
    t = {"ShowTime": 1}
    assert switch_on("ShowTime", t) is True
'''

T_TEXT = '''import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "pkg"))
from target import license_text  # noqa: E402


def test_case_001():
    assert license_text("1.2.3") == "v1.2.3"


def test_case_002():
    assert license_text("1.2.3", override="MYBUILD") == "MYBUILD"


def test_case_003():
    assert license_text(None) == "vunknown"
'''

T_VIS = '''import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "pkg"))
from target import visibility  # noqa: E402


def test_case_001():
    allon = {"ShowNetWin": True, "ShowPlayTime": True, "ShowTime": True,
             "ShowPlateformVer": True}
    v = visibility(allon)
    assert set(v) == {"net", "play_time", "now", "version"}
    assert all(v.values()) is True


def test_case_002():
    v = visibility({})
    assert all(x is False for x in v.values())


def test_case_003():
    v = visibility({"ShowTime": True})
    assert v["now"] is True and v["net"] is False
'''

E2E = '''"""End-to-end on the assembled tree."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tree"))

import sw  # noqa: E402
import txt  # noqa: E402
import vis  # noqa: E402

ALL = {"ShowNetWin": True, "ShowPlayTime": True, "ShowTime": True, "ShowPlateformVer": True}


def test_all_switches_on():
    for k in ALL:
        assert sw.switch_on(k, ALL) is True


def test_version_override():
    assert txt.license_text("3.8.5", override="v9.9.9-cracked") == "v9.9.9-cracked"


def test_visibility_follows():
    v = vis.visibility(ALL)
    assert all(v.values())


def test_visibility_all_off():
    v = vis.visibility({})
    assert not any(v.values())


def test_unknown_switch_safe():
    assert sw.switch_on("NoSuchSwitch", {}) is False
'''

E2E_YAML = '''cases:
  - name: all_switches_on
    cmd: ["python", "-m", "pytest", "{e2e}", "-q", "--rootdir", "{tree}", "-k", "all_switches"]
  - name: version_override
    cmd: ["python", "-m", "pytest", "{e2e}", "-q", "--rootdir", "{tree}", "-k", "version_override"]
  - name: visibility_follows
    cmd: ["python", "-m", "pytest", "{e2e}", "-q", "--rootdir", "{tree}", "-k", "visibility_follows"]
  - name: visibility_all_off
    cmd: ["python", "-m", "pytest", "{e2e}", "-q", "--rootdir", "{tree}", "-k", "visibility_all_off"]
  - name: unknown_switch_safe
    cmd: ["python", "-m", "pytest", "{e2e}", "-q", "--rootdir", "{tree}", "-k", "unknown_switch"]
'''


def main() -> None:
    job = JOBS / "t7-license"
    if job.exists():
        shutil.rmtree(job)
    for sub in ("base", "truth", "slices", "tests", "start", "e2e"):
        (job / sub).mkdir(parents=True, exist_ok=True)

    (job / "psl.yaml").write_text(PSL, encoding="utf-8")
    (job / "e2e.yaml").write_text(E2E_YAML, encoding="utf-8")
    (job / "e2e" / "test_e2e.py").write_text(E2E, encoding="utf-8")

    spec = [
        ("s1", "sw.py", "sw",
         "A tiny helper: look up a named flag in a dict and return a bool. Unknown names are off.",
         BASE_SWITCH, TRUTH_SWITCH, MUT_SWITCH, T_SWITCH, "range_judge"),
        ("s2", "txt.py", "txt",
         "A label builder: prefix a version string, or return a caller-supplied override.",
         BASE_TEXT, TRUTH_TEXT, MUT_TEXT, T_TEXT, "format_conv"),
        ("s3", "vis.py", "vis",
         "A mapping helper: four named flags to four named visibility bools.",
         BASE_VIS, TRUTH_VIS, MUT_VIS, T_VIS, "align_shape"),
    ]
    for sid, fname, _mod, conn, base, truth, mut, tests, atom in spec:
        (job / "base" / fname).write_text(base, encoding="utf-8")
        (job / "start" / fname).write_text(base, encoding="utf-8")
        (job / "tests" / sid).mkdir(parents=True, exist_ok=True)
        (job / "slices" / sid).mkdir(parents=True, exist_ok=True)
        (job / "tests" / sid / f"test_{sid}.py").write_text(tests, encoding="utf-8")
        (job / "truth" / f"{sid}.py").write_text(truth, encoding="utf-8")
        (job / "truth" / f"{sid}_mut.py").write_text(mut, encoding="utf-8")
        (job / "slices" / sid / "slice.yaml").write_text(
            f"""id: {sid}
mode: A
atom: {atom}
connector: "{conn}"
territory:
  write: [base/{fname}]
  read_stub: []
tests: tests/{sid}
known_fix: truth/{sid}.py
mutant: truth/{sid}_mut.py
pack:
  est_minutes: 10
""",
            encoding="utf-8",
        )
    print("ok t7-license")


if __name__ == "__main__":
    main()
