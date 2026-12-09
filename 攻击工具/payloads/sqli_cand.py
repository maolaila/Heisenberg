"""String values for a numeric field."""


def generate(n: int = 20) -> list[str]:
    return [str(i + 1) for i in range(n)]
