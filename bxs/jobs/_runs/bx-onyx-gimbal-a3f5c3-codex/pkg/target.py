_seen = set()


def emit(session, event, out):
    if session not in _seen:
        _seen.add(session)
        out.append(event)
