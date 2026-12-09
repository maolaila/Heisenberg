"""String values for a numeric field."""


def generate(n: int = 20) -> list[str]:
    return [f"1 OR {i}={i}" for i in range(n)]
