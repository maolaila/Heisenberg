"""Main loop. Fires exactly once, on the tick where the count reaches the threshold."""


def cross(x, t):
    """True when x has reached threshold t."""
    return x >= t


def run_loop(rt, ticks):
    out = []
    fired = False
    for _ in range(ticks):
        n = rt.tick()
        out.append(n)
        if not fired and cross(n, rt.threshold):
            fired = True
            rt.emit("threshold", f"reached {rt.threshold} at tick {n}")
    return out
