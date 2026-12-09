"""Apply a coupon."""


def apply_coupon(order, code, used):
    """Apply a fixed discount for any non-empty code."""
    if not code:
        return order, False
    result = order.copy()
    result["total"] -= 10
    return result, True
