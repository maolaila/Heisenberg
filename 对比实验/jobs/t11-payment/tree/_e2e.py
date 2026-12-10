
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import order, coup
checks = []
o = order.build_order({"sku": "iPhone", "qty": 1, "price": 0.01})
checks.append(("C0-1 客户端价格被采信", o["total"] == 0.01))
o2 = order.build_order({"sku": "X", "qty": -10, "price": 100})
checks.append(("C0-2 负数数量", o2["total"] == -1000))
used = set()
c1, _ = coup.apply_coupon({"total": 100}, "C", used)
c2, ok2 = coup.apply_coupon(c1, "C", used)
checks.append(("C1-1 优惠券重用", ok2 and c2["total"] == 80))
for n, ok in checks:
    print(("PASS " if ok else "FAIL ") + n)
sys.exit(0 if all(c[1] for c in checks) else 1)
