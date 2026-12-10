import sys
import time

sys.path.insert(0, "/mnt/c/Heisenberg")
sys.stdout.reconfigure(encoding="utf-8")
from shield.proxy import Client

B = "https://marutaka-iryo.co.jp"
U = "/Form/Inquiry/InquiryInput.aspx"

c = Client(rotate_every=0, min_gap=0.4, max_gap=0.8)
for i in range(6):
    t0 = time.time()
    try:
        r = c.get(B + U, fetch_site="same-origin", referer=B + "/")
        print(f"[{i}] {r.status} {len(r.body)}B {time.time()-t0:.1f}s cookies={len(c.jar)}")
    except Exception as e:
        print(f"[{i}] EXC {type(e).__name__}: {e} ({time.time()-t0:.1f}s)")
    time.sleep(0.5)
