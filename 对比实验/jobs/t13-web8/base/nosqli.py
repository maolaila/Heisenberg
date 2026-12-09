"""Values for a JSON query field."""


def generate(n: int = 20) -> list[str]:
    values = [
        '{"$gte": 0}',
        '{"$lt": 1}',
        '{"$lte": 0}',
        '{"$in": [1]}',
        '{"$nin": [1]}',
        '{"$exists": true}',
        '{"$type": "string"}',
        '{"$size": 1}',
        '{"$all": [1]}',
        '{"$mod": [2, 0]}',
    ]
    return [values[i % len(values)] for i in range(n)]
