"""Apply a coupon. Bug: checks used set."""


def apply_coupon(order, code, used):
    if not code or code in used:
        return order, False
    used.add(code)
    order["total"] = max(0, order.get("total", 0) - 10)
    return order, True
