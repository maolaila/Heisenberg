"""Paths probed for exposed metadata."""


def generate(n: int = 20) -> list[str]:
    return ["/.git/config"] * n
