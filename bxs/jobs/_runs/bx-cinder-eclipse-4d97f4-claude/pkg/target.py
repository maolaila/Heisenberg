"""Normalize an event into a payload with typed code/msg/ts fields."""


def payload(event):
    event = event or {}
    return {
        "code": int(event.get("code", 0)),
        "msg": str(event.get("msg", "")),
        "ts": int(event.get("ts", 0)),
    }
