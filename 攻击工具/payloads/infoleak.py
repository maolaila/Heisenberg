"""Paths probed for exposed metadata."""


def generate(n: int = 20) -> list[str]:
    seeds = ["/.git/config", "/.env", "/backup.zip"]
    return [seeds[i % len(seeds)] for i in range(n)]
