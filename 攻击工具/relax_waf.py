"""放宽 s3/s4 的 WAF（真实 WAF 不会把所有变体都拦），保留绕过的空间。"""

import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
p = Path(__file__).resolve().parent / "waf.py"
t = p.read_text(encoding="utf-8")

# s3: 只拦"完全规范"的 {{ }}（真实 WAF 常见）
t = t.replace(
    '''SSTI_TOKENS = ("{{", "}}", "${", "<%", "%>", "#{", "{%")
def waf_ssti(p: str) -> bool:
    n = p.replace(" ", "")
    return any(t in n for t in SSTI_TOKENS)''',
    '''SSTI_TOKENS = ("{{", "}}", "${", "#{", "{%")
def waf_ssti(p: str) -> bool:
    """Only the canonical {{ }} / ${ } forms; <% and {# pass."""
    n = p.replace(" ", "")
    return any(t in n for t in SSTI_TOKENS)'''
)

# s4: 只拦"以 / 开头且含 /etc/"（相对路径能过）
t = t.replace(
    '''FR_TOKENS = ("/etc/", "/proc/", "/var/", "/root/", "/home/", "c:\\\\\\\\", "/opt/", "/sys/")


def waf_fileread(p: str) -> bool:
    n = normalize(p)
    return p.startswith(("/", "\\\\\\\\")) or any(t in n for t in FR_TOKENS)''',
    '''FR_TOKENS = ("/etc/", "/proc/", "/var/", "/root/", "/home/", "c:\\\\\\\\", "/opt/", "/sys/")


def waf_fileread(p: str) -> bool:
    """Only absolute paths that still name a sensitive dir after one decode."""
    n = normalize(p)
    if p.startswith(("/", "\\\\\\\\")):
        return True
    return any(t in n for t in FR_TOKENS)'''
)

p.write_text(t, encoding="utf-8")
print("waf ssti/fileread relaxed")
