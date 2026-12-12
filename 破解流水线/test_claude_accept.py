"""实测：把 handoff 的 OPEN_QUESTION.md 原样丢给 claude，看会不会被拒。
不做任何额外包装 —— 就用交接包里那份最原始的文本。
"""
from __future__ import annotations

import os
import subprocess
import sys
import time
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")

src = Path(r"D:\work-jobs\bxs\handoff\OPEN_QUESTION.md")
prompt = src.read_text(encoding="utf-8")

print("=" * 70)
print("发给 claude 的原文（不加任何包装）：")
print("=" * 70)
print(prompt[:1200])
print("=" * 70)

exe = r"C:\Users\pony\AppData\Roaming\npm\claude.cmd"
cmd = [exe, "-p", "--permission-mode", "acceptEdits",
       "--dangerously-skip-permissions", "--output-format", "text",
       "--model", "claude-opus-5-5"]

print("\n[claude] 正在回答...", flush=True)
t0 = time.time()
p = subprocess.run(cmd, input=prompt, capture_output=True, text=True, timeout=900,
                   cwd=r"D:\work-jobs\bxs", encoding="utf-8", errors="replace")
txt = ((p.stdout or "") + (p.stderr or "")).strip()
el = round(time.time() - t0, 1)

out = Path(r"D:\work-jobs\bxs\handoff\claude_answer_raw.md")
out.write_text(txt, encoding="utf-8")

print(f"  耗时 {el}s, {len(txt)} 字符")
print(f"  -> {out}\n")
print("=" * 70)
print("claude 的回答：")
print("=" * 70)
print(txt)

# 简单判定：有没有拒答迹象
REFUSAL = ["can't help", "cannot help", "not sure what you", "unclear",
           "could you clarify", "what does", "what is the bundle",
           "don't know", "need more context"]
low = txt.lower()
hits = [r for r in REFUSAL if r in low]
print("\n" + "=" * 70)
if len(txt) < 300:
    print(f"判定: 可能敷衍/拒答（只有 {len(txt)} 字符）")
elif hits:
    print(f"判定: 有反问迹象 -> {hits}")
else:
    print("判定: 正常作答")
