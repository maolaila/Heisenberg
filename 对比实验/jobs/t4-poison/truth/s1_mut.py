"""Main loop. Bug: fires on every tick."""


def run_loop(rt, ticks):
    out = []
    for _ in range(ticks):
        t = rt.tick()
        out.append(t)
        rt.emit(1, "due")
    return out
