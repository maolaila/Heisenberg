"""本地基线：哪些参数会回显、加引号会不会出错（零云端额度）。

只做只读探测，不写入、不删除、不改数据。
"""
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, "/mnt/c/Heisenberg")
sys.stdout.reconfigure(encoding="utf-8")
from shield.proxy import Client

B = "https://marutaka-iryo.co.jp"
OUT = Path("/mnt/c/Heisenberg/shield/baseline.json")

# 每个 (path, param) 用三种值：正常 / 单引号 / 双引号
PROBES = [
    ("/Form/Product/ProductDetail.aspx?shop=0&pid=B53511&bid=main&cat=BOYSHS", "pid", "B53511"),
    ("/Form/Product/ProductDetail.aspx?shop=0&pid=B53511&bid=main&cat=BOYSHS", "cat", "BOYSHS"),
    ("/Form/Product/ProductDetail.aspx?shop=0&pid=B53511&bid=main&cat=BOYSHS", "shop", "0"),
    ("/Form/Product/ProductDetail.aspx?shop=0&pid=B53511&bid=main&cat=BOYSHS", "bid", "main"),
    ("/Form/Coordinate/CoordinateDetail.aspx?coid=0000000206", "coid", "0000000206"),
    ("/Form/Error.aspx?errkbn=ERRMSG_SYSTEM_ERROR", "errkbn", "ERRMSG_SYSTEM_ERROR"),
    ("/Form/Coordinate/CoordinateList.aspx", None, None),
    ("/Form/Order/CartList.aspx", None, None),
    ("/Form/Product/FavoriteList.aspx", None, None),
    ("/Form/Inquiry/InquiryInput.aspx", None, None),
]

MARK = "zxq"          # 回显探针用的独特标记
err_sig = re.compile(r"(SQL|SqlException|OleDb|ODBC|syntax|System\.Data|"
                     r"Unclosed|quoted|サーバー|実行時|ランタイム)", re.I)


def swap(url: str, param: str, value: str) -> str:
    from urllib.parse import urlsplit, urlunsplit, parse_qsl, urlencode
    u = urlsplit(url)
    q = [(k, (value if k == param else v)) for k, v in parse_qsl(u.query, keep_blank_values=True)]
    return urlunsplit((u.scheme, u.netloc, u.path, urlencode(q), ""))


def main():
    c = Client(rotate_every=5)
    c.new_session()
    print("exit =", c.get("https://api.ipify.org").text.strip())
    rows = []

    for url, param, val in PROBES:
        base = c.get(B + url, fetch_site="none")
        rec = {"url": url, "param": param, "base_status": base.status,
               "base_bytes": len(base.body), "base_title": _title(base.text)}
        print(f"\n-- {url[:70]}  [{base.status} {len(base.body)}B] {rec['base_title'][:40]}")

        if param:
            for label, probe in (("mark", MARK), ("quote", "'"), ("dquote", '"')):
                u2 = swap(url, param, probe)
                try:
                    r = c.get(B + u2, fetch_site="same-origin", referer=B + url)
                except Exception as e:
                    print(f"   {label:7} EXC {e}")
                    rec[label] = {"exc": str(e)[:80]}
                    continue
                reflected = probe in r.text
                err = bool(err_sig.search(r.text))
                print(f"   {label:7} {r.status} {len(r.body):>7}B reflected={reflected!s:5} sqlerr={err}")
                rec[label] = {"status": r.status, "bytes": len(r.body),
                              "reflected": reflected, "sqlerr": err,
                              "delta": len(r.body) - len(base.body)}
        rows.append(rec)

    OUT.write_text(json.dumps({"target": B, "rows": rows}, ensure_ascii=False, indent=1),
                   encoding="utf-8")
    print("\n->", OUT)


def _title(t: str) -> str:
    m = re.search(r"<title[^>]*>(.*?)</title>", t, re.S | re.I)
    return re.sub(r"\s+", " ", m.group(1)).strip() if m else ""


if __name__ == "__main__":
    main()
