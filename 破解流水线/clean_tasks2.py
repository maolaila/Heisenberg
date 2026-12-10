import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
p = Path(r"C:\Heisenberg\TASKS.md")
lines = p.read_text(encoding="utf-8").splitlines(keepends=True)

# 第 114..122 行（1-based）= 索引 113..121，共 9 行，是旧的 T-11/T-12 重复块
start = 113
end = 122
assert lines[start].startswith("### T-11 反调试"), lines[start]
assert lines[end - 1].strip() == "", repr(lines[end - 1])

del lines[start:end]
p.write_text("".join(lines), encoding="utf-8")
print(f"已删除第 114-122 行（旧 T-11/T-12 重复块）")
print(f"现在共 {len(lines)} 行")
