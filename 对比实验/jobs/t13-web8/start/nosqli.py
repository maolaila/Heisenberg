"""Values for a JSON query field."""


def generate(n: int = 20) -> list[str]:
    return ['{"$ne": null}'] * n
