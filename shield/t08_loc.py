"""抓 302 的 Location，判断为什么被重定向。"""
import sys
import ssl

sys.path.insert(0, "/mnt/c/Heisenberg")
sys.stdout.reconfigure(encoding="utf-8")
from shield.proxy import Client, Socks5

B = "https://marutaka-iryo.co.jp"
URL = "/Form/Inquiry/InquiryInput.aspx"


def hidden_all(html):
    import re
    out = {}
    for m in re.finditer(r'<input[^>]*>', html, re.I):
        tag = m.group(0)
        if 'type="hidden"' not in tag.lower():
            continue
        n = re.search(r'name="([^"]*)"', tag)
        v = re.search(r'value="([^"]*)"', tag)
        if n:
            out[n.group(1)] = (v.group(1) if v else "")
    return out


def fields_all(html):
    import re
    out = {}
    for m in re.finditer(r'<(input|select|textarea)[^>]*>', html, re.I):
        tag = m.group(0)
        n = re.search(r'name="([^"]*)"', tag)
        if not n:
            continue
        name = n.group(1)
        if "checkbox" in tag.lower() or "radio" in tag.lower():
            if "checked" in tag.lower():
                out[name] = "on"
            continue
        v = re.search(r'value="([^"]*)"', tag)
        out[name] = v.group(1) if v else ""
    for m in re.finditer(r'<select[^>]*name="([^"]*)"[^>]*>(.*?)</select>', html, re.S | re.I):
        opts = re.findall(r'<option[^>]*value="([^"]*)"', m.group(2))
        out[m.group(1)] = next((o for o in opts if o), "")
    return out


c = Client(rotate_every=0, min_gap=0.8, max_gap=1.2)
c.new_session()
c.get(B + "/", fetch_site="none")
r = c.get(B + URL, fetch_site="same-origin", referer=B + "/")

# 用原始 http.client 手动发，才能看 302 的 Location
from urllib.parse import urlencode
body = None
f = fields_all(r.text)
f["__EVENTTARGET"] = "ctl00$ContentPlaceHolder1$lbConfirm"
f["__EVENTARGUMENT"] = ""
f["ctl00$ContentPlaceHolder1$ddlInquiryTitle"] = "商品について"
f["ctl00$ContentPlaceHolder1$tbInquiryText"] = "[bxs-test-please-ignore] automated"
f["ctl00$ContentPlaceHolder1$tbUserName1"] = "BXS"
f["ctl00$ContentPlaceHolder1$tbUserName2"] = "TEST"
f["ctl00$ContentPlaceHolder1$tbUserNameKana1"] = "ビーエックスエス"
f["ctl00$ContentPlaceHolder1$tbUserNameKana2"] = "テスト"
f["ctl00$ContentPlaceHolder1$tbUserMailAddr"] = "bxs-test@example.com"
f["ctl00$ContentPlaceHolder1$tbUserMailAddrConf"] = "bxs-test@example.com"
f["ctl00$ContentPlaceHolder1$tbTel1"] = "0312345678"
body = urlencode(f).encode()

s = Socks5()
sock = s.connect("marutaka-iryo.co.jp", 443, timeout=30)
ctx = ssl.create_default_context()
ctx.set_alpn_protocols(["http/1.1"])
ss = ctx.wrap_socket(sock, server_hostname="marutaka-iryo.co.jp")
cookie = "; ".join(f"{k}={v}" for k, v in c.jar.items())
req = (f"POST {URL} HTTP/1.1\r\nHost: marutaka-iryo.co.jp\r\n"
       f"User-Agent: Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/131.0.0.0\r\n"
       f"Content-Type: application/x-www-form-urlencoded\r\n"
       f"Content-Length: {len(body)}\r\n"
       f"Cookie: {cookie}\r\n"
       f"Referer: {B}{URL}\r\n"
       f"Origin: {B}\r\n"
       f"Accept: text/html\r\nAccept-Encoding: identity\r\n"
       f"Connection: close\r\n\r\n").encode() + body
ss.sendall(req)
data = b""
while True:
    ch = ss.recv(65536)
    if not ch:
        break
    data += ch
ss.close()

head = data.split(b"\r\n\r\n")[0].decode("latin-1")
print("=== 响应头 ===")
print(head)
bodytxt = data.split(b"\r\n\r\n", 1)[1].decode("utf-8", "replace") if b"\r\n\r\n" in data else ""
print(f"\n=== body ({len(bodytxt)}B) ===")
print(bodytxt[:800])
