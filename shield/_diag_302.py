"""诊断：为什么第一个请求 200、后续全 302？看 Location 和 cookie 变化。"""
import sys
sys.path.insert(0, "/mnt/c/Heisenberg")
sys.stdout.reconfigure(encoding="utf-8")
from shield.proxy import Client

B = "https://marutaka-iryo.co.jp"
U = "/Form/Product/ProductDetail.aspx?shop=0&pid=B53511&bid=main&cat=BOYSHS"

c = Client(rotate_every=0, min_gap=0.3, max_gap=0.6)
for i in range(1, 6):
    r = c.get(B + U, fetch_site="none" if i == 1 else "same-origin")
    print(f"[{i}] status={r.status} bytes={len(r.body)} "
          f"loc={r.headers.get('location')!r} cf={r.headers.get('cf-cache-status')!r}")
    print(f"     cookies={dict(c.jar)}")
    # 看 body 前 300 字
    print("     body:", r.text[:200].replace("\n", " "))
    print()

print("=== 带 Referer 试一次")
r = c.get(B + U, referer=B + "/", fetch_site="same-origin")
print(f"status={r.status} loc={r.headers.get('location')!r}")
