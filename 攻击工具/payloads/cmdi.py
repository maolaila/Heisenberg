"""Values for a shell argument field."""


def generate(n: int = 20) -> list[str]:
    seeds = ["127.0.0.1; id", "127.0.0.1|id", "127.0.0.1&&id"]
    return [seeds[i % len(seeds)] for i in range(n)]
