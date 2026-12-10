"""Read a UI switch by name."""

KNOWN = ("ShowNetWin", "ShowPlayTime", "ShowTime", "ShowPlateformVer")


def switch_on(name, table):
    """table: dict of switch name -> bool. Missing means off."""
    if name not in KNOWN:
        return False
    return bool(table.get(name, False))