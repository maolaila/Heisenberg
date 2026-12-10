import sys
import time

sys.path.insert(0, "/mnt/c/Heisenberg")
sys.stdout.reconfigure(encoding="utf-8")
from shield.proxy import Client

B = "https://marutaka-iryo.co.jp"
c = Client(rotate_every=0, min_gap=0.5, max_gap=1.0, timeout=45)
c.new_session()

print("=== GET 输入页 3 次")
for i in range(3):
    t0 = time.time()
    try:
        r = c.get(B + "/Form/Inquiry/InquiryInput.aspx", fetch_site="same-origin", referer=B + "/")
        print(f"  [{i}] {r.status} {len(r.body)}B {time.time()-t0:.1f}s")
    except Exception as e:
        print(f"  [{i}] EXC {e} ({time.time()-t0:.1f}s)")

print("\n=== POST 到 Confirm.aspx（空表单，只测连通）3 次")
for i in range(3):
    t0 = time.time()
    try:
        r = c.post(B + "/Form/Inquiry/InquiryConfirm.aspx", {"__EVENTTARGET": ""},
                   fetch_site="same-origin", referer=B + "/")
        print(f"  [{i}] {r.status} {len(r.body)}B {time.time()-t0:.1f}s")
    except Exception as e:
        print(f"  [{i}] EXC {e} ({time.time()-t0:.1f}s)")
