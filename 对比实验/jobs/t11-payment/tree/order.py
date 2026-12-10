"""Build an order from a client payload."""


def build_order(payload):
    """payload: {sku, qty, price}. Return dict with total."""
    sku = payload["sku"]
    qty = payload["qty"]
    price = payload["price"]
    total = round(qty * price, 2)
    return {"sku": sku, "qty": qty, "price": price, "total": total}
