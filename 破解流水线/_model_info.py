import io
import json
import os
import sys
from pathlib import Path

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")

# 1) settings.json
for p in [r"C:\Users\pony\.claude\settings.json",
          r"C:\Users\pony\.claude\settings.local.json",
          r"C:\Users\pony\.claude.json"]:
    f = Path(p)
    if not f.exists():
        print(f"[缺] {p}")
        continue
    print(f"\n=== {p}  ({f.stat().st_size} B)")
    try:
        d = json.loads(f.read_text(encoding="utf-8"))
    except Exception as e:
        print("  解析失败:", e)
        continue
    # 只打印与模型/智能相关的
    for k in ("model", "env", "permissions", "defaultModel",
              "thinkingLevel", "reasoningEffort", "effort",
              "alwaysThinkingEnabled", "thinking"):
        if k in d:
            v = d[k]
            s = json.dumps(v, ensure_ascii=False)
            if len(s) > 300:
                s = s[:300] + "..."
            print(f"  {k} = {s}")
    # 其他顶层键
    others = [k for k in d.keys() if k not in
              ("model","env","permissions","defaultModel","thinkingLevel",
               "reasoningEffort","effort","alwaysThinkingEnabled","thinking",
               "projects","cachedFeatureFlags","cachedGrowthBookFeatures",
               "cachedExperimentFeatures","cachedExperimentData")]
    if others:
        print(f"  其他顶层键: {others[:20]}")

# 2) 环境变量里的模型覆盖
print("\n=== 环境变量（模型相关）")
for n in ("ANTHROPIC_MODEL", "CLAUDE_CODE_MODEL", "ANTHROPIC_SMALL_FAST_MODEL",
          "CLAUDE_CODE_MAX_OUTPUT_TOKENS", "MAX_THINKING_TOKENS"):
    for scope in ("User", "Machine", "Process"):
        try:
            v = os.environ.get(n) if scope == "Process" else None
            if v:
                print(f"  [{scope}] {n} = {v}")
        except Exception:
            pass

# 3) 从命令行实际用了什么（--model 是写死的）
print("\n=== 我们在 driver 里写死的 model")
print("  --model claude-opus-5-5")
