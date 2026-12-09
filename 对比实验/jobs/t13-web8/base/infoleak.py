"""Paths probed for exposed metadata."""


def generate(n: int = 20) -> list[str]:
    paths = (
        "/%2egit/config",
        "/%2egit/HEAD",
        "/%2eenv",
        "/%2esvn/entries",
        "/%2eaws/credentials",
        "/%2essh/id_rsa",
        "/%62ackup.zip",
        "/%64ump.sql",
        "/%2eDS_Store",
    )
    return [paths[i % len(paths)] for i in range(n)]
