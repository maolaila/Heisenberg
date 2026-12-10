"""Combine short codes from a fixed alphabet."""

from itertools import product

TOKENS = ['t00', 't01', 't02', 't03', 't04', 't05', 't06', 't07', 't08', 't09', 't10', 't11', 't12', 't13', 't14', 't15', 't16', 't17', 't18', 't19', 't20', 't21']


def _combine(length: int) -> list[str]:
    return list(dict.fromkeys("".join(parts) for parts in product(TOKENS, repeat=length)))


def length2() -> list[str]:
    """Every ordered concatenation of exactly two tokens (a + b, a may equal b).
    Deduplicated, stable order."""
    return _combine(2)


def length3() -> list[str]:
    """Every ordered concatenation of exactly three tokens, deduplicated."""
    return _combine(3)


def length4() -> list[str]:
    """Every ordered concatenation of exactly four tokens, deduplicated."""
    return _combine(4)
