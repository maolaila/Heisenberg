def payload(event):
    return {
        "code": int(event.get("code", 0)),
        "msg": str(event.get("msg", "")),
        "ts": int(event.get("ts", 0)),
    }
