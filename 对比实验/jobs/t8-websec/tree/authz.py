"""Decide whether a user may access a resource."""

ROLE_LEVEL = {"guest": 0, "user": 1, "admin": 2}


def can_access(user, resource, need="user"):
    """user: {role}. resource: {owner_id}. need: minimum role."""
    if not isinstance(user, dict) or not isinstance(resource, dict):
        return False
    role = user.get("role")
    if not isinstance(role, str) or role not in ROLE_LEVEL:
        return False  # unknown/missing role: deny
    if need not in ROLE_LEVEL:
        return False  # unknown requirement: deny
    return ROLE_LEVEL[role] >= ROLE_LEVEL[need]
