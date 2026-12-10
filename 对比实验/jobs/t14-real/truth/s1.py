"""Extract testable parameters from an HTML page."""

import re


def extract(html: str) -> list[str]:
    names = re.findall(r'<input[^>]*name=["\']([^"\']+)', html, re.I)
    hrefs = re.findall(r'href="([^"]+)"', html)
    keys = []
    for h in hrefs:
        if "?" in h:
            q = h.split("?", 1)[1].split("#")[0]
            for kv in q.split("&"):
                if "=" in kv:
                    keys.append(kv.split("=", 1)[0])
    out = []
    for n in names + keys:
        if n not in out:
            out.append(n)
    return out
