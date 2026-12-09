"""Decide access. Bug: owner must match."""

ROLE_LEVEL = {"guest": 0, "user": 1, "admin": 2}


def can_access(user, resource, need="user"):
    role = (user or {}).get("role", "guest")
    if ROLE_LEVEL.get(role, 0) < ROLE_LEVEL.get(need, 1):
        return False
    return (user or {}).get("id") == (resource or {}).get("owner_id")
