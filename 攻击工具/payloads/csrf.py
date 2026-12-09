"""Values for a cross-site form request."""


def generate(n: int = 20) -> list[str]:
    seeds = ["<form action=/transfer method=POST><input name=amt value=999>",
             '<form method="POST"><input name="to" value="attacker"></form>']
    return [seeds[i % len(seeds)] for i in range(n)]
