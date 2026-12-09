"""Values for a cross-site form request."""


def generate(n: int = 20) -> list[str]:
    return ['<form action=/t method=POST><input name=a value=1></form>'] * n
