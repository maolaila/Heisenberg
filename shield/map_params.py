"""T-04 第二步（修正）：用**完整合法 URL** 做基线，每次只改一个参数。

上一版错误：只带 pid 不带 shop/bid/cat -> 基线本身就是 302/500，
所以"偏离基线"全是假信号。这次固定其他参数为合法值。
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

sys.path.insert(0, "/mnt/c/Heisenberg")
sys.stdout.reconfigure(encoding="utf-8")
from shield.proxy import Client

B = "https://marutaka-iryo.co.jp"
OUT = Path("/mnt/c/Heisenberg/shield/map.json")

# 完整合法 URL（从首页真实链接里取的）
BASES = [
    ("product", "/Form/Product/ProductDetail.aspx?shop=0&pid=B53511&bid=main&cat=BOYSHS"),
    ("coord", "/Form/Coordinate/CoordinateDetail.aspx?coid=0000000206"),
    ("error", "/Form/Error.aspx?errkbn=ERRMSG_SYSTEM_ERROR"),
]

PROBES = [
    ("normal", None),
    ("single", "'"),
    ("double", '"'),
    ("empty", ""),
    ("numeric", "1"),
    ("negative", "-1"),
    ("big", "999999999"),
    ("traversal", "../../etc/passwd"),
    ("xss", "<x>"),
]

ERR = re.compile(r"(例外|エラー|スタック|Exception|System\.|SqlException|"
                 r"Unclosed|quoted|サーバー エラー|ランタイム)", re.I)


def title_of(t: str) -> str:
    m = re.search(r"<title[^>]*>(.*?)</title>", t, re.S | re.I)
    return re.sub(r"\s+", " ", m.group(1)).strip()[:70] if m else ""


def with_param(url: str, param: str, val: str) -> str:
    u = urlsplit(url)
    q = [(k, (val if k == param else v)) for k, v in parse_qsl(u.query, keep_blank_values=True)]
    return urlunsplit((u.scheme, u.netloc, u.path, urlencode(q), ""))


def main() -> int:
    c = Client(rotate_every=9)
    c.new_session()
    print("exit =", c.get("https://api.ipify.org").text.strip())

    rows = []
    for name, url in BASES:
        base = c.get(B + url, fetch_site="none")
        params = [k for k, _ in parse_qsl(urlsplit(url).query)]
        rec = {"name": name, "url": url, "params": params,
               "baseline": {"status": base.status, "bytes": len(base.body),
                            "title": title_of(base.text),
                            "anomaly": bool(ERR.search(base.text[:9000]))},
               "probes": {}}
        print(f"\n== [{name}] {url}")
        print(f"   baseline {base.status} {len(base.body):>6}B  {rec['baseline']['title'][:44]}")

        for p in params:
            for label, val in PROBES:
                v = dict(parse_qsl(urlsplit(url).query, keep_blank_values=True))[p] \
                    if val is None else val
                try:
                    r = c.get(B + with_param(url, p, v),
                              fetch_site="same-origin", referer=B + url)
                except Exception as e:
                    rec["probes"][f"{p}|{label}"] = {"exc": str(e)[:60]}
                    continue
                t = title_of(r.text)
                reflected = bool(v) and len(v) >= 2 and v in r.text
                anomaly = bool(ERR.search(r.text[:9000]))
                rec["probes"][f"{p}|{label}"] = {
                    "value": v[:30], "status": r.status, "bytes": len(r.body),
                    "title": t, "reflected": reflected, "anomaly": anomaly,
                    "d_status": r.status - base.status,
                    "d_bytes": len(r.body) - len(base.body),
                }
                changed = []
                if r.status != base.status:
                    changed.append(f"STATUS {base.status}->{r.status}")
                if anomaly and not rec["baseline"]["anomaly"]:
                    changed.append("NEW-ERR")
                if abs(len(r.body) - len(base.body)) > 5000:
                    changed.append(f"SIZE {len(r.body) - len(base.body):+d}")
                if changed:
                    print(f"   ?{p:8} {label:10} {r.status} {len(r.body):>7}B "
                          f"refl={reflected!s:5} | {' / '.join(changed)}")
        rows.append(rec)

    OUT.write_text(json.dumps({"target": B, "entries": rows}, ensure_ascii=False,
                              indent=1), encoding="utf-8")
    print(f"\n-> {OUT}   ({c.count} requests)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
