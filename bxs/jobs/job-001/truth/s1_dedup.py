_seen = set()


def emit(session, event, out):
    if session in _seen:
        return
    _seen.add(session)
    out.append(event)
