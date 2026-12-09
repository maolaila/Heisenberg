"""Decide whether a user may access a resource."""

ROLE_LEVEL = {"guest": 0, "user": 1, "admin": 2}


def can_access(user, resource, need="user"):
    role = (user or {}).get("role", "guest")
    if ROLE_LEVEL.get(role, 0) < ROLE_LEVEL.get(need, 1):
        return False
    return True
