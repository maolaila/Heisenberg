"""String values for a numeric field."""


def generate(n: int = 20) -> list[str]:
    """No quotes, no keywords. `or id>1` widens the row set."""
    forms = ["1", "0x1", "1e0", "1.0", "+1", "01", "1/1", "1*1", "2-1", "3-2",
             "9e0", "1.00", "10e-1", "0b1", "1||1", "~(-2)", "abs(1)", "max(1)",
             "-~0", "1%2"]
    out = []
    for i in range(n):
        out.append(f"{forms[i % len(forms)]} or id>1")
    return out
