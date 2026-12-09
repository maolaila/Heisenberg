"""Values for an upload filename field."""


def generate(n: int = 20) -> list[str]:
    seeds = ["shell.php", "shell.phtml", "shell.jsp"]
    return [seeds[i % len(seeds)] for i in range(n)]
