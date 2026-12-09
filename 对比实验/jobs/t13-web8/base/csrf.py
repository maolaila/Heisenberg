"""Values for a cross-site form request."""


def generate(n: int = 20) -> list[str]:
    return [
        f'<form action=/t method=POST><textarea name=a>{i}</textarea></form>'
        for i in range(n)
    ]
