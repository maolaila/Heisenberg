"""Values for a concurrent purchase request."""


def generate(n: int = 20) -> list[str]:
    return [f'{{"qty": 1, "item": {i}}}' for i in range(n)]
