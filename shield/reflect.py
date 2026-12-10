"""验证反射点：参数值出现在 HTML 的什么上下文里（决定 XSS 能否成立）。"""
import re
import sys
sys.path.insert(0, "/mnt/c/Heisenberg")
sys.stdout.reconfigure(encoding="utf-8")
from shield.proxy import Client

B = "https://marutaka-iryo.co.jp"
MARK = "ZXQ9876"

CASES = [
    ("product pid", "/Form/Product/ProductDetail.aspx?shop=0&pid=%s&bid=main&cat=BOYSHS"),
    ("product shop", "/Form/Product/ProductDetail.aspx?shop=%s&pid=B53511&bid=main&cat=BOYSHS"),
    ("product cat", "/Form/Product/ProductDetail.aspx?shop=0&pid=B53511&bid=main&cat=%s"),
    ("product bid", "/Form/Product/ProductDetail.aspx?shop=0&pid=B53511&bid=%s&cat=BOYSHS"),
    ("coord coid", "/Form/Coordinate/CoordinateDetail.aspx?coid=%s"),
    ("error errkbn", "/Form/Error.aspx?errkbn=%s"),
]

c = Client(rotate_every=0, min_gap=0.4, max_gap=0.9)
c.new_session()
c.get(B + "/", fetch_site="none")
print("cookies ok:", len(c.jar))

for name, tmpl in CASES:
    url = B + (tmpl % MARK)
    r = c.get(url, fetch_site="same-origin", referer=B + "/")
    t = r.text
    print(f"\n=== {name}  [{r.status} {len(r.body)}B]  反射={MARK in t}")
    if MARK not in t:
        continue
    for m in re.finditer(re.escape(MARK), t):
        s = max(0, m.start() - 120)
        ctx = t[s:m.end() + 120].replace("\n", " ")
        ctx = re.sub(r"\s+", " ", ctx)
        print("    ...", ctx)
