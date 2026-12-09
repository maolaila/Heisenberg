"""Pre-run checks. Bug: mutates runtime."""


def before_start(rt):
    rt.main_loop_hits.append("guard")
    return True
