"""Build an order. Bug: ignores qty sign."""


def build_order(payload):
    qty = abs(int(payload.get("qty", 1)))
    price = float(payload.get("price", 0))
    return {"sku": payload.get("sku"), "qty": qty, "total": qty * price}
