"""String values for a free-text field."""


def generate(n: int = 20) -> list[str]:
    return [f'&lt;button onpointerenter=console.log({i})&gt;hover&lt;/button&gt;' for i in range(n)]
