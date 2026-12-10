"""诊断：大 body 的 POST 是否导致 rep=0x04。"""
import re
import sys
import time

sys.path.insert(0, "/mnt/c/Heisenberg")
sys.stdout.reconfigure(encoding="utf-8")
from shield.proxy import Client

B = "https://marutaka-iryo.co.jp"
c = Client(rotate_every=0, min_gap=0.6, max_gap=1.0, timeout=60)
c.new_session()
c.get(B + "/", fetch_site="none")

for size in (100, 2000, 8000, 12000, 20000):
    body = "x" * size
    t0 = time.time()
    try:
        r = c.post(B + "/Form/Inquiry/InquiryConfirm.aspx",
                   {"__EVENTTARGET": "", "pad": body},
                   fetch_site="same-origin", referer=B + "/")
        print(f"  size={size:>6} -> {r.status} {len(r.body)}B {time.time()-t0:.1f}s")
    except Exception as e:
        print(f"  size={size:>6} -> EXC {e} ({time.time()-t0:.1f}s)")
    time.sleep(1.0)
