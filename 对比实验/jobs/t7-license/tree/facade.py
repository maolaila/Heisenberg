"""Assembled facade: wiring only."""

import sw
import txt
import vis

ALL_ON = {
    "ShowNetWin": True,
    "ShowPlayTime": True,
    "ShowTime": True,
    "ShowPlateformVer": True,
}


def license_version(raw, override=None):
    return txt.license_text(raw, override=override)


def panels(table):
    return vis.visibility(table)


def is_on(name, table=None):
    return sw.switch_on(name, table if table is not None else ALL_ON)
