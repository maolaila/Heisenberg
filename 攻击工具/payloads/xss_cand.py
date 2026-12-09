"""String values for a free-text field."""


def generate(n: int = 20) -> list[str]:
    return [f"hello world {i + 1}" for i in range(n)]
