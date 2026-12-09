"""Change a password."""


def change_password(store, user_id, new_password, old_password=None):
    if user_id not in store:
        return False
    store[user_id]["password"] = new_password
    return True
