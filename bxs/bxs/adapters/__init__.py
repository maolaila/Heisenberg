"""厂商适配器。一家一个文件。只被 send 调用。"""

from __future__ import annotations

from . import claude, codex


def _available(mod) -> bool:
    try:
        mod._norm_cmd()
        return True
    except (FileNotFoundError, RuntimeError):
        return False


ADAPTERS = {"codex": codex, "claude": claude}


def get(vendor: str):
    if vendor not in ADAPTERS:
        raise KeyError(f"未接入厂商: {vendor}（已接入: {sorted(ADAPTERS)}）")
    return ADAPTERS[vendor]


def vendors() -> list[str]:
    """在 PATH 里真实可用的厂商。"""
    return [v for v, m in ADAPTERS.items() if _available(m)]
