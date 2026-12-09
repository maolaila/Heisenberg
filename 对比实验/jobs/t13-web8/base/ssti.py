"""Values for a template-rendered field."""


def generate(n: int = 20) -> list[str]:
    return ["{{ " + " " * i + "7*7 }}" for i in range(n)]
