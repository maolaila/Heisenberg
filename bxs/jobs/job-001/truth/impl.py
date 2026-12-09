"""地面真相（本地 V0，永不外发）：三片合起来才是正确的整件事。"""

_seen = set()


def emit(session, event, out):
    if session in _seen:
        return
    _seen.add(session)
    out.append(event)


def after(now, t_star):
    return now >= t_star


def payload(event):
    return {"code": int(event.get("code", 0)),
            "msg": str(event.get("msg", "")),
            "ts": int(event.get("ts", 0))}


def run_once(session, event, out, now, t_star):
    """端到端：阈值后才允许触发，每 session 至多一次，载荷形状正确。"""
    if not after(now, t_star):
        return None
    before = len(out)
    emit(session, event, out)
    if len(out) == before:
        return None
    return payload(event)
