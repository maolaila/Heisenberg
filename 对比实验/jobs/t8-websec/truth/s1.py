"""Build a WHERE clause from a dict of filters."""

ALLOWED = ("id", "name", "status", "owner_id", "created_at")


def build_where(filters):
    if not filters:
        return " WHERE 1=1"
    parts = []
    for col, val in filters.items():
        if col not in ALLOWED:
            continue
        parts.append(f"{col} = '{val}'")
    return " WHERE " + " AND ".join(parts) if parts else " WHERE 1=1"
