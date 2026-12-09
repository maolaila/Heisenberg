"""Read a UI switch by name."""

KNOWN = ("ShowNetWin", "ShowPlayTime", "ShowTime", "ShowPlateformVer")


def switch_on(name, table):
    """table: dict of switch name -> bool. Missing means off."""
    raise NotImplementedError
