"""Read a UI switch by name."""

KNOWN = ("ShowNetWin", "ShowPlayTime", "ShowTime", "ShowPlateformVer")


def switch_on(name, table):
    if name not in KNOWN:
        return False
    return bool(table.get(name, False))
