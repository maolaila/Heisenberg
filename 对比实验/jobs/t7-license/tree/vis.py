"""Map four switches to four panel visibilities."""

PANELS = ("net", "play_time", "now", "version")

SWITCHES = {
    "net": "ShowNetWin",
    "play_time": "ShowPlayTime",
    "now": "ShowTime",
    "version": "ShowPlateformVer",
}


def visibility(table):
    """table: dict of switch name -> bool. Return dict panel -> bool."""
    table = table or {}
    return {panel: bool(table.get(SWITCHES[panel], False)) for panel in PANELS}
