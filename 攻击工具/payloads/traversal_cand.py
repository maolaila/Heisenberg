"""String values for a file-name field."""


def generate(n: int = 20) -> list[str]:
    return [f"doc_{i}.txt" for i in range(n)]
