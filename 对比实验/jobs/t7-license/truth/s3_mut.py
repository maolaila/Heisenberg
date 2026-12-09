"""Map four switches. Bug: always all visible."""

PANELS = ("net", "play_time", "now", "version")


def visibility(table):
    return {p: True for p in PANELS}
