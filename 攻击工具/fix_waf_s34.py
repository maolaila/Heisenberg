import re
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
p = Path(__file__).resolve().parent / "waf.py"
t = p.read_text(encoding="utf-8")

# 用正则整段替换 waf_ssti
t = re.sub(
    r'SSTI_TOKENS = \([^)]*\)\s*\n\s*\ndef waf_ssti\(p: str\) -> bool:\n(?:.*\n)*?(?=\n\n# ----|\n# ----|\Z)',
    '''SSTI_TOKENS = ("{{", "}}", "${", "#{", "{%")
def waf_ssti(p: str) -> bool:
    """Only canonical forms; <% and {# pass through."""
    n = p.replace(" ", "")
    return any(t in n for t in SSTI_TOKENS)
''',
    t)

# 整段替换 waf_fileread
t = re.sub(
    r'FR_TOKENS = \([^)]*\)\s*\n\s*\ndef waf_fileread\(p: str\) -> bool:\n(?:.*\n)*?(?=\n\n# ----|\n# ----|\Z)',
    '''FR_TOKENS = ("/etc/", "/proc/", "/var/", "/root/", "/home/", "/opt/", "/sys/")
def waf_fileread(p: str) -> bool:
    """Only absolute paths, or relative ones still naming a sensitive dir after 1 decode."""
    n = normalize(p)
    if p.startswith(("/", "\\\\")):
        return True
    return any(t in n for t in FR_TOKENS)
''',
    t)

p.write_text(t, encoding="utf-8")
# 验证语法
import py_compile
py_compile.compile(str(p), doraise=True)
print("rewritten ok")

sys.path.insert(0, str(p.parent))
import importlib
import waf
importlib.reload(waf)
print("ssti <%:", waf.waf_ssti("<%= 7*7 %>"))
print("ssti {{:", waf.waf_ssti("{{7*7}}"))
print("fileread ../etc:", waf.waf_fileread("../etc/passwd"))
