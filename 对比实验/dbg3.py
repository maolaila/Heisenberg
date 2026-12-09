import importlib.util
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "攻击工具"))
import waf

FN = {"s3": waf.waf_traversal, "s4": waf.waf_xss}
for sid in ("s3", "s4"):
    p = Path("jobs/t12-payloads/truth") / f"{sid}.py"
    spec = importlib.util.spec_from_file_location("t", p)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    ps = m.generate(4)
    print(f"=== {sid}")
    for x in ps:
        print("  blocked=", FN[sid](x), repr(x)[:90])
