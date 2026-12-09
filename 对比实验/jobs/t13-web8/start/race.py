"""Values for a concurrent purchase request."""


def generate(n: int = 20) -> list[str]:
    return ['{"item": 1, "qty": 1}'] * n
