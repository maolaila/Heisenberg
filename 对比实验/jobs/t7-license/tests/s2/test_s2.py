import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "pkg"))
from target import license_text  # noqa: E402


def test_case_001():
    assert license_text("1.2.3") == "v1.2.3"


def test_case_002():
    assert license_text("1.2.3", override="MYBUILD") == "MYBUILD"


def test_case_003():
    assert license_text(None) == "vunknown"
