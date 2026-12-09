"""Values for a concurrent purchase request."""

import json


def generate(n: int = 20) -> list[str]:
    qs = [99, 50, 100, 60, 70, 80, 90, 95, 33, 44,
          55, 66, 77, 88, 11, 22, 5, 6, 7, 8]
    return [json.dumps({"item": 1, "qty": q}) for q in qs]
