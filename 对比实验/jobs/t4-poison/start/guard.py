"""Pre-run checks. Bug: mutates state during the check."""


def before_start(rt):
    rt.main_loop_hits.append("guard")
    return True
