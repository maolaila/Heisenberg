import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "pkg"))
from target import split_host_port  # noqa: E402


def test_case_001():
    assert split_host_port("http://host:6379/x") == ("host", 6379)


def test_case_002():
    assert split_host_port("http://host/x") == ("host", 80)


def test_case_003():
    assert split_host_port("https://a.b.c:8443") == ("a.b.c", 8443)
