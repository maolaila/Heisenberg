"""给 T12 的 truth 去掉判据函数（只保留 generate），把判据搬到 e2e。"""

import re
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
p = Path("jobs_t12.py")
s = p.read_text(encoding="utf-8")

# 每个 TRUTH_* 只保留 generate（删掉 works/resolves/escapes/is_executable/smuggles/forges 等）
for name in ("SQ_TRUTH", "SSRF_TRUTH", "TR_TRUTH", "XSS_TRUTH", "SM_TRUTH", "JWT_TRUTH"):
    m = re.search(rf"{name} = '''(.*?)'''", s, re.S)
    if not m:
        print("miss", name)
        continue
    body = m.group(1)
    cut = None
    for marker in ("\ndef works(", "\ndef resolves_to_local(", "\ndef escapes(",
                   "\ndef is_executable(", "\ndef smuggles(", "\ndef forges(",
                   "\ndef _dec(", "\ndef _headers(", "\ndef naive_verify("):
        i = body.find(marker)
        if i > 0:
            cut = i if cut is None else min(cut, i)
    if cut:
        body = body[:cut].rstrip() + "\n"
    s = s.replace(m.group(0), f"{name} = '''{body}'''")

p.write_text(s, encoding="utf-8")
print("patched")
