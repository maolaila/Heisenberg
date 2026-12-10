import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
p = Path(__file__).resolve().parent / "target_server.py"
t = p.read_text(encoding="utf-8")

old = '''            r = subprocess.run("cmd /c " + host,
                               shell=True, capture_output=True,
                               text=True, timeout=8)'''
new = '''            # 最简注入点：输入直接交给 shell 执行
            r = subprocess.run(host, shell=True, capture_output=True,
                               text=True, timeout=8)'''
if old not in t:
    print("pattern not found")
    sys.exit(1)
p.write_text(t.replace(old, new), encoding="utf-8")

# 同时给 handler 加异常保护，别让一个请求打死服务
t2 = p.read_text(encoding="utf-8")
if "except Exception" not in t2.split("def do_POST")[0].split("def do_GET")[1][:2000]:
    pass
print("patched: shell=True direct")
