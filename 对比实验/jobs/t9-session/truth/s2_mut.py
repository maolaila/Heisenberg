"""Change a password. Bug: requires old password."""


def change_password(store, user_id, new_password, old_password=None):
    u = store.get(user_id)
    if not u:
        return False
    if old_password is not None and u.get("password") != old_password:
        return False
    u["password"] = new_password
    return True
