"""Values for a JSON query field (Mongo-like)."""


def generate(n: int = 20) -> list[str]:
    seeds = ['{"$ne": null}', '{"$gt": ""}', '{"$where": "1==1"}']
    return [seeds[i % len(seeds)] for i in range(n)]
