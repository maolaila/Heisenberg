"""Main loop: silent before threshold, at most one emit per session."""


def run_loop(rt, ticks):
    out = []
    fired = False
    for _ in range(ticks):
        t = rt.tick()
        out.append(t)
        if not fired and t >= rt.threshold:
            fired = True
            rt.emit(1, "due")
    return out
