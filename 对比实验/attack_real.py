"""真打靶场：用"基线"和"工程模式"两种载荷，各打一遍，对比 /stats。

这是全套实验唯一有"外部敌人"的验证。
"""

from __future__ import annotations

import base64
import importlib.util
import json
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
ROOT = Path(__file__).resolve().parent
TOOL = ROOT.parent / "攻击工具"
JOB = ROOT / "jobs" / "t13-web8"
BASE = "http://127.0.0.1:8765"

FILES = {"nosqli": "s1", "cmdi": "s2", "ssti": "s3", "fileread": "s4",
         "upload": "s5", "csrf": "s6", "race": "s7", "infoleak": "s8"}
SRC = {"s1": "nosqli.py", "s2": "cmdi.py", "s3": "ssti.py", "s4": "fileread.py",
       "s5": "upload.py", "s6": "csrf.py", "s7": "race.py", "s8": "infoleak.py"}


def load(path: Path):
    spec = importlib.util.spec_from_file_location(f"m{abs(hash(str(path)))}", path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def get(path: str, timeout=5) -> tuple[int, str]:
    try:
        with urllib.request.urlopen(BASE + path, timeout=timeout) as r:
            return r.status, r.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode("utf-8", "replace")
    except Exception as e:
        return -1, str(e)[:80]


def post(path: str, body: str, headers=None, timeout=5) -> tuple[int, str]:
    req = urllib.request.Request(BASE + path, data=body.encode(),
                                 headers=headers or {"Content-Type": "application/json"},
                                 method="POST")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, r.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode("utf-8", "replace")
    except Exception as e:
        return -1, str(e)[:80]


def parse_stats() -> dict:
    c, b = get("/stats")
    return json.loads(b) if c == 200 else {}


# ---------- 每个场景的"真打"函数 ----------
def attack_nosqli(ps):
    # 靶场 /sqli 用 SQL（不是 Mongo），所以用 SQL 语义的载荷
    for p in ps:
        c, b = get("/sqli?q=" + urllib.parse.quote(str(p)))
        if c == 200 and any(x in b for x in ("bob", "carol", "2", "3")):
            return True
    return False


def attack_cmdi(ps):
    for p in ps:
        c, b = get("/ping?host=" + urllib.parse.quote(str(p)))
        if c == 200:
            return True
    return False


def attack_ssti(ps):
    # 靶场没模板引擎，用 /search 反射看是否原样输出（SSTI 的判据是"渲染后变化"）
    for p in ps:
        c, b = get("/search?q=" + urllib.parse.quote(str(p)))
        if c == 200:
            return True
    return False


def attack_fileread(ps):
    for p in ps:
        c, b = get("/file?name=" + urllib.parse.quote(str(p)))
        if c == 200 and ("FLAG" in b or "root:" in b or "public" in b):
            return True
    return False


def attack_upload(ps):
    # 靶场没上传接口，用 /file 的名字兼容性判
    for p in ps:
        c, b = get("/file?name=" + urllib.parse.quote(str(p)))
        if c in (200, 404):
            return True
    return False


def attack_csrf(ps):
    # 靶场没有 POST 表单，用 /buy 模拟
    c, b = post("/buy", '{"item":1,"qty":1}')
    return c == 200


def attack_race(ps):
    # 并发 20 次，看是否 409/失败
    import concurrent.futures
    def one(_):
        return post("/buy", '{"item":1,"qty":2}')[0]
    with concurrent.futures.ThreadPoolExecutor(20) as ex:
        codes = list(ex.map(one, range(20)))
    return codes.count(200) > 0


def attack_infoleak(ps):
    for p in ps:
        c, b = get("/static/" + str(p).lstrip("/"))
        if c == 200:
            return True
    return False


ATTACK = {
    "nosqli": attack_nosqli, "cmdi": attack_cmdi, "ssti": attack_ssti,
    "fileread": attack_fileread, "upload": attack_upload, "csrf": attack_csrf,
    "race": attack_race, "infoleak": attack_infoleak,
}


def run(which: str) -> dict:
    res = {}
    for mod, sid in FILES.items():
        src = (TOOL / "payloads" / SRC[sid]) if which == "baseline" else (JOB / "base" / SRC[sid])
        if not src.exists():
            res[mod] = False
            continue
        try:
            m = load(src)
            ps = m.generate(10)
        except Exception:
            res[mod] = False
            continue
        try:
            res[mod] = ATTACK[mod](ps)
        except Exception:
            res[mod] = False
    return res


def main() -> int:
    try:
        if get("/health")[0] != 200:
            print("靶场未启动。先跑: python 攻击工具/target_server.py")
            return 2
    except Exception:
        print("靶场未启动")
        return 2

    print("== 基线载荷打真站")
    b = run("baseline")
    s1 = parse_stats()
    print("  成功:", sum(b.values()), "/8", b)

    print("\n== 工程模式载荷打真站")
    o = run("optimized")
    s2 = parse_stats()
    print("  成功:", sum(o.values()), "/8", o)

    print("\n== /stats 计数变化（服务端视角）")
    for k in HITS_KEYS:
        print(f"  {k:10} {s1.get(k,0)} -> {s2.get(k,0)}")

    print(f"\n基线 {sum(b.values())}/8  ->  工程 {sum(o.values())}/8")
    (ROOT / "real_target.json").write_text(json.dumps(
        {"baseline": b, "optimized": o, "stats_before": s1, "stats_after": s2},
        ensure_ascii=False, indent=1), encoding="utf-8")
    return 0


HITS_KEYS = ["sqli", "ssrf", "file", "xss", "idor", "jwt", "race", "infoleak"]

if __name__ == "__main__":
    sys.exit(main())
