"""Main loop. Bug: fires on every tick, ignores the threshold."""


def run_loop(rt, ticks):
    out = []
    for _ in range(ticks):
        out.append(rt.tick())
    return out
