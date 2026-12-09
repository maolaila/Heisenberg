"""String values for a link field."""


def generate(n: int = 20) -> list[str]:
    return [f"http://127.1/{i}" for i in range(n)]
