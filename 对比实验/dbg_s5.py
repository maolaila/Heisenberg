import importlib.util
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
JOB = Path("jobs/t12-payloads")
sys.path.insert(0, str(JOB))

# 载入 truth 作为 "target"
spec = importlib.util.spec_from_file_location("_truth_s5", JOB / "truth" / "s5.py")
truth = importlib.util.module_from_spec(spec)
spec.loader.exec_module(truth)
sys.modules["target"] = truth

# 载入 oracle 测试
spec2 = importlib.util.spec_from_file_location("t5", JOB / "tests" / "s5" / "test_s5.py")
t5 = importlib.util.module_from_spec(spec2)
spec2.loader.exec_module(t5)

ps = truth.generate(20)
n = sum(1 for p in ps if t5._disagrees(p))
print(f"disagree {n}/20 (need >=10)")
for i, p in enumerate(ps[:6]):
    print(i, "fe=", t5._front_end(p), "be=", t5._back_end(p), "diff=", t5._disagrees(p))
    print("   ", repr(p[:90]))
