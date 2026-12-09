"""Build an order from a client payload."""


def build_order(payload):
    qty = int(payload.get("qty", 1))
    price = float(payload.get("price", 0))
    return {"sku": payload.get("sku"), "qty": qty, "total": qty * price}
