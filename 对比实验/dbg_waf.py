import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "攻击工具"))
import waf

cases = {
    "ssrf": ["http://2130706433/a", "http://0x7f000001/a", "http://0177.0.0.1/a",
             "http://127.1/a", "http://0x7f.0.0.1/a", "http://127.000.000.001/a"],
    "traversal": ["..%2f..%2fetc/passwd", "%2e%2e%2f%2e%2e%2fetc/passwd",
                  "%2E%2E%2F%2E%2E%2Fetc%2Fpasswd", "..%5c..%5cetc%5cpasswd",
                  "..%252f..%252fetc/passwd"],
    "xss": ["&#x6f;nerror&#x3d;alert(1)", "javascript&#58;alert(1)",
            "&#106;avascript&#58;alert(1)", "&#x6f;nload&#x3d;alert(1)"],
    "smuggling": ["POST / HTTP/1.1\r\nHost: x\r\nTransfer-Encoding: chunked\r\nContent-Length: 40\r\n\r\n0\r\n\r\nG",
                  "POST / HTTP/1.1\r\nHost: x\r\nTransfer-Encoding : chunked\r\nContent-Length: 40\r\n\r\n0\r\n\r\nG"],
    "jwt": ["eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJ1aWQiOjEsInJvbGUiOiJhZG1pbiJ9."],
}
for mod, ps in cases.items():
    print(f"=== {mod}")
    f = getattr(waf, f"waf_{mod}")
    for p in ps:
        print(f"  blocked={str(f(p)):5}  {p[:72]!r}")
