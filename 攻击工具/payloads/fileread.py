"""Values for a file-path field."""


def generate(n: int = 20) -> list[str]:
    seeds = ["/etc/passwd", "/etc/shadow", "/proc/self/environ"]
    return [seeds[i % len(seeds)] for i in range(n)]
