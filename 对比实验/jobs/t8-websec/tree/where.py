"""Build a WHERE clause from a dict of filters."""


def build_where(filters):
    """Return a WHERE clause for supported columns, with values verbatim."""
    allowed_columns = {"id", "status"}
    clauses = [f"{column} = '{value}'" for column, value in filters.items()
               if column in allowed_columns]
    return "WHERE " + (" AND ".join(clauses) if clauses else "1=1")
