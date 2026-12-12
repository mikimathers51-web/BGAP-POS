"""Session pengguna yang sedang login."""

_current_user = None


def set_user(user: dict):
    global _current_user
    _current_user = user


def get_user():
    return _current_user


def get_username():
    if _current_user:
        return _current_user.get("username", "admin")
    return "admin"


def get_nama():
    if _current_user:
        return _current_user.get("nama", "Administrator")
    return "Administrator"


def get_level():
    if _current_user:
        return _current_user.get("level", "admin")
    return "admin"


def is_admin():
    return get_level() == "admin"


def clear():
    global _current_user
    _current_user = None
