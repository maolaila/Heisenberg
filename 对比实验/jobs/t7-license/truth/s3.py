"""Map four switches to four panel visibilities."""

PANELS = ("net", "play_time", "now", "version")

_MAP = {
    "net": "ShowNetWin",
    "play_time": "ShowPlayTime",
    "now": "ShowTime",
    "version": "ShowPlateformVer",
}


def visibility(table):
    return {p: bool(table.get(_MAP[p], False)) for p in PANELS}
