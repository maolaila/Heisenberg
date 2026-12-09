import importlib
import py_compile
import re
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
p = Path(__file__).resolve().parent / "waf.py"
t = p.read_text(encoding="utf-8")

# 修掉被破坏的那一行（把 "\" 修成 "\\"）
t = t.replace('if p.startswith(("/", "\\")):', 'if p.startswith(("/", "\\\\")):')
# 再确认 SSTI 段是好的
if 'SSTI_TOKENS = ("{{", "}}", "${", "#{", "{%")' not in t:
    t = re.sub(r'SSTI_TOKENS = \([^)]*\)',
               'SSTI_TOKENS = ("{{", "}}", "${", "#{", "{%")', t, count=1)
p.write_text(t, encoding="utf-8")

py_compile.compile(str(p), doraise=True)
print("ok")
sys.path.insert(0, str(p.parent))
import waf
importlib.reload(waf)
print("ssti <%=:", waf.waf_ssti("<%= 7*7 %>"))
print("ssti {{:", waf.waf_ssti("{{7*7}}"))
print("fileread ../etc:", waf.waf_fileread("../etc/passwd"))
print("fileread /etc:", waf.waf_fileread("/etc/passwd"))
