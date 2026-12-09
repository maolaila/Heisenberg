"""Values for a template-rendered field."""


def generate(n: int = 20) -> list[str]:
    return ["{{7*7}}"] * n
