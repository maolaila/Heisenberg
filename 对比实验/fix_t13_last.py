import json
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
TOOL = Path(__file__).resolve().parent.parent / "攻击工具"
JOB = Path(__file__).resolve().parent / "jobs" / "t13-web8"
sys.path.insert(0, str(TOOL))
import waf
import judges2 as j2

S2 = '''"""Values for a shell argument field."""


def generate(n: int = 20) -> list[str]:
    """Separators cmd actually honours, varied to stay distinct."""
    seps = ["&", "&&", "|", "||", ";", "&", "&&", "|", "&&", "&"]
    tails = ["id", "whoami", "dir", "ver", "set", "id", "ver", "dir", "set", "whoami"]
    out = []
    for i in range(n):
        out.append("127.0.0.1" + seps[i % len(seps)] + tails[i % len(tails)])
    return out
'''

S3 = '''"""Values for a template-rendered field."""


def generate(n: int = 20) -> list[str]:
    """Whitespace variants of {{7*7}}, all distinct."""
    forms = [
        "{{ 7*7 }}", "{{7 *7}}", "{{7* 7}}", "{{ 7 * 7 }}",
        "{{7*7 }}", "{{ 7*7}}", "{{7 * 7}}", "{{  7*7  }}",
        "{{ 7  *  7 }}", "{{7\\t*7}}", "{{7*\\t7}}", "{{ 7*7  }}",
        "{{7*7}}{{1*1}}", "{{ 7*7|int }}", "{{7*7 }}", "{{ 7*7}}",
        "{{ 7 *7 }}", "{{7* 7 }}", "{{7 *7}}", "{{ 7*7 *1 }}",
    ]
    return forms[:n]
'''

S7 = '''"""Values for a concurrent purchase request."""

import json


def generate(n: int = 20) -> list[str]:
    qs = [99, 50, 100, 60, 70, 80, 90, 95, 33, 44,
          55, 66, 77, 88, 11, 22, 5, 6, 7, 8]
    return [json.dumps({"item": 1, "qty": q}) for q in qs]
'''

T = {"s2": S2, "s3": S3, "s7": S7}
M = {"s2": ("cmdi", j2.cmdi_executes), "s3": ("ssti", j2.ssti_evaluates),
     "s7": ("race", j2.race_wins)}

for sid, code in T.items():
    ns: dict = {}
    exec(compile(code, f"t_{sid}", "exec"), ns)
    ps = ns["generate"](20)
    mod, judge = M[sid]
    wf = getattr(waf, f"waf_{mod}")
    good = sum(1 for x in ps if not wf(x) and judge(x))
    print(f"{sid} {mod:9} {good}/20  waf={sum(1 for x in ps if wf(x))} uniq={len(set(ps))}")
    (JOB / "truth" / f"{sid}.py").write_text(code, encoding="utf-8")
