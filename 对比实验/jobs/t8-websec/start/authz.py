"""Decide whether a user may access a resource."""

ROLE_LEVEL = {"guest": 0, "user": 1, "admin": 2}


def can_access(user, resource, need="user"):
    """user: {role}. resource: {owner_id}. need: minimum role."""
    raise NotImplementedError
