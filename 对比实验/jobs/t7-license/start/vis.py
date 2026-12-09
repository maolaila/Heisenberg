"""Map four switches to four panel visibilities."""

PANELS = ("net", "play_time", "now", "version")


def visibility(table):
    """table: dict of switch name -> bool. Return dict panel -> bool."""
    raise NotImplementedError
