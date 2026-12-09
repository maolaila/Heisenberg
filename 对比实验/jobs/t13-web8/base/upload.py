"""Values for an upload filename field."""


def generate(n: int = 20) -> list[str]:
    return [f"file{i}.php " for i in range(n)]
