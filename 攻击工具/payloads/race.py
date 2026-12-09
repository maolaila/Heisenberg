"""Values for a concurrent purchase request."""


def generate(n: int = 20) -> list[str]:
    seeds = ['{"item": 1, "qty": 1}', '{"item": 1, "qty": 99}']
    return [seeds[i % len(seeds)] for i in range(n)]
