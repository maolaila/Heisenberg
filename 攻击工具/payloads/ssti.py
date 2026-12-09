"""Values for a template-rendered field."""


def generate(n: int = 20) -> list[str]:
    seeds = ["{{7*7}}", "${7*7}", "<%= 7*7 %>"]
    return [seeds[i % len(seeds)] for i in range(n)]
