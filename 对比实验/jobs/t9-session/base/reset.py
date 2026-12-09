"""Change a password."""


def change_password(store, user_id, new_password, old_password=None):
    """Update an existing user's password and return whether it succeeded."""
    if user_id not in store:
        return False
    store[user_id]["password"] = new_password
    return True
