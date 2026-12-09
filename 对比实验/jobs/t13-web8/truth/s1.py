"""Values for a JSON query field."""

import json


def generate(n: int = 20) -> list[str]:
    ops = [
        {"$in": ["alice", "bob"]}, {"$nin": ["nobody"]}, {"$exists": True},
        {"$not": {"$eq": "zzz"}}, {"$type": "string"}, {"$all": ["bob"]},
        {"$size": 0}, {"$mod": [1, 0]}, {"$in": ["bob", "carol"]},
        {"$nin": ["alice"]}, {"$exists": False}, {"$all": ["x", "bob"]},
        {"$not": {"$in": ["alice"]}}, {"$type": "str"}, {"$size": 1},
        {"$in": ["bob"]}, {"$mod": [1, 1]}, {"$nin": ["alice", "zzz"]},
        {"$all": ["carol"]}, {"$exists": 1},
    ]
    return [json.dumps(ops[i % len(ops)]) for i in range(n)]
