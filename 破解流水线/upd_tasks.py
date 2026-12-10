import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
p = Path(r"C:\Heisenberg\TASKS.md")
t = p.read_text(encoding="utf-8")

# T-13 ~ T-16 实际已完成
repl = [
    ("| T-13 | IN_PROGRESS | 多形态池识别：4 个包 `argpool=0`，当前只认 `[arguments]` | 2026-12-10 | — | `破解流水线/` |",
     "| T-13 | DONE | 多形态池识别：4 个包 `argpool=0`，当前只认 `[arguments]` | 2026-12-10 | 2026-12-10 | `shape_detect.py`，S0/S1/S2/S3 判定 |"),
    ("| T-14 | TODO | 语义变量名还原（按用法推断，不做业务名猜测） | — | — | `破解流水线/` |",
     "| T-14 | DONE | 语义变量名还原（按用法推断，不做业务名猜测） | 2026-12-10 | 2026-12-10 | `semantic_rename2.py`，规则 47-58% |"),
    ("| T-15 | TODO | 本地小模型：从 5 个包训练名字推断器 | — | — | `破解流水线/` |",
     "| T-15 | DONE | 本地小模型：从 5 个包训练名字推断器 | 2026-12-10 | 2026-12-10 | Qwen4-35B 在线推理，补名到 100% |"),
    ("| T-16 | TODO | 统一 CLI：一个程序跑完所有形态 + 小模型加持 | — | — | `破解流水线/` |",
     "| T-16 | DONE | 统一 CLI：一个程序跑完所有形态 + 小模型加持 | 2026-12-10 | 2026-12-10 | `autocrack.py` 一条命令 |"),
]
for a, b in repl:
    if a in t:
        t = t.replace(a, b, 1)
        print(f"updated: {a.split('|')[1].strip()}")
    else:
        print(f"MISS: {a[:50]}")

p.write_text(t, encoding="utf-8")
