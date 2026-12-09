_seen = set()


def emit(session, event, out):
    out.append(event)
