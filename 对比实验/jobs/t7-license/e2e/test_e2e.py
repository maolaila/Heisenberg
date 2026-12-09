"""End-to-end on the assembled tree."""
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
