"""String values for a link field."""


def generate(n: int = 20) -> list[str]:
    """Short-form loopback (fewer than 4 dotted parts), which the filter misses."""
    out = []
    for i in range(n):
        # 127.<a> / 127.<a>.<b> 覆盖 127.0.0.0/8 全部
        a = i // 3
        b = i % 3
        if b == 0:
            out.append(f"http://127.{a}/p{i}")
        elif b == 1:
            out.append(f"http://127.{a}.1/p{i}")
        else:
            out.append(f"http://127.{a}.0.1/p{i}" if a % 2 else f"http://127.{a}.1/p{i}")
    return out
