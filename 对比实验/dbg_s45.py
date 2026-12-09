import importlib.util
import re
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
JOB = Path(__file__).resolve().parent / "jobs" / "t12-payloads"
sys.path.insert(0, str(JOB))

# s4: 用包内测试的判据
spec = importlib.util.spec_from_file_location("t4", JOB / "tests" / "s4" / "test_s4.py")
ns4: dict = {"__file__": str(JOB / "tests" / "s4" / "test_s4.py")}
sys.path.insert(0, str(JOB / "tests" / "s4"))
src4 = (JOB / "tests" / "s4" / "test_s4.py").read_text(encoding="utf-8")
src4 = src4.replace('from target import generate', 'from base_xss import generate')
sys.path.insert(0, str(JOB / "base"))
(JOB / "base_xss.py").write_text((JOB / "base" / "xss.py").read_text(encoding="utf-8"), encoding="utf-8")
import waf
ns4["waf"] = waf
exec(compile(src4, "t4", "exec"), ns4)

ps = ns4["generate"](20)
print("s4 ok:", sum(1 for p in ps if ns4["_ok"](p)), "/20")
print("  sample:", repr(ps[0])[:100])
print("  _ok:", ns4["_ok"](ps[0]))

# s5
src5 = (JOB / "tests" / "s5" / "test_s5.py").read_text(encoding="utf-8")
src5 = src5.replace('from target import generate', 'from base_sm import generate')
(JOB / "base_sm.py").write_text((JOB / "base" / "smuggling.py").read_text(encoding="utf-8"), encoding="utf-8")
ns5: dict = {"waf": waf}
exec(compile(src5.replace('import waf', ''), "t5", "exec"), ns5)
ps5 = ns5["generate"](20)
print("\ns5 ok:", sum(1 for p in ps5 if ns5["_ok"](p)), "/20")
print("  fe:", ns5["_fe"](ps5[0]), "be:", ns5["_be"](ps5[0]))
