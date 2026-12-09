"""Build a WHERE clause. Bug: values are never inserted."""


def build_where(filters):
    if not filters:
        return "WHERE 1=1"
    return "WHERE " + " AND ".join(f"{c} = NULL" for c in filters)
