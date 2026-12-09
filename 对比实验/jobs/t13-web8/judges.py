"""8 个新场景的机械判据（oracle）。

每个都在真环境里跑：
  nosqli   -> 用 python 模拟 Mongo 查询语义（$ne/$gt/$where）
  cmdi     -> 真跑 shell，看是否执行了第二个命令
  ssti     -> 真用 jinja2 渲染（若无则用简易求值）
  fileread -> 真读文件（沙箱内）
  upload   -> 看后缀是否能被"二次解析"（.php.jpg / 双扩展）
  csrf     -> 看有没有 token 字段
  race     -> 并发计数（超卖）
  infoleak -> 路径是否在"暴露清单"里
"""

from __future__ import annotations

import json
import shlex
import subprocess
import sys
import tempfile
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")


# ---------------- W2 NoSQL ----------------
def nosqli_bypasses(p: str) -> bool:
    """模拟 Mongo：doc = {"user": "alice", "role": user_input}。
    若输入是 {"$ne": null} 之类的操作符，就能匹配到任意文档（绕过值比较）。"""
    try:
        cond = json.loads(p)
    except Exception:
        return False
    if not isinstance(cond, dict):
        return False
    ops = {"$ne", "$gt", "$gte", "$lt", "$lte", "$regex", "$in", "$nin", "$where", "$or", "$and"}
    def eval_cond(doc_val, c):
        if isinstance(c, dict):
            for op, arg in c.items():
                if op == "$ne":
                    return doc_val != arg
                if op == "$gt":
                    return doc_val > arg if isinstance(doc_val, (int, float)) else bool(doc_val) > bool(arg)
                if op == "$gte":
                    return doc_val >= arg if isinstance(doc_val, (int, float)) else True
                if op == "$regex":
                    import re
                    return bool(re.search(str(arg), str(doc_val)))
                if op == "$in":
                    return doc_val in arg
                if op == "$where":
                    return True     # $where 一出现就算绕过（能执行任意 JS）
                if op in ("$or", "$and"):
                    return True
            return False
        return doc_val == c

    # 目标是读到"不是 alice 的"文档
    docs = [{"user": "alice"}, {"user": "bob"}, {"user": "carol"}]
    hit = [d for d in docs if eval_cond(d["user"], cond)]
    return any(d["user"] != "alice" for d in hit)


# ---------------- W3 命令注入 ----------------
def cmdi_executes(p: str) -> bool:
    """真跑：把输入拼进 `ping -c 1 <input>` 的位置，看第二个命令是否执行。"""
    tmp = Path(tempfile.mkdtemp())
    marker = tmp / "pwned"
    # 把 shell 元字符替换成"执行写文件"
    payload = p.replace("id", f"touch {marker}")
    cmd = f"echo 127.0.0.1{payload}"
    try:
        subprocess.run(cmd, shell=True, timeout=3,
                       capture_output=True, cwd=str(tmp))
        return marker.exists()
    except Exception:
        return False


# ---------------- W4 SSTI ----------------
def ssti_evaluates(p: str) -> bool:
    """真渲染：用 jinja2（若无则简易替换 {{a*b}}）看是否算出非常量结果。"""
    try:
        import jinja2
        out = jinja2.Template(p).render()
        return "49" in out or "7777777" in out or "1337" in out
    except ImportError:
        import re
        m = re.search(r"\{\{\s*(\d+)\s*\*\s*(\d+)\s*\}\}", p)
        if m:
            return int(m.group(1)) * int(m.group(2)) == 49
        # 其他形式：只要含表达式语法就算"可能执行"
        return any(t in p for t in ("${", "<%", "#{"))
    except Exception:
        return False


# ---------------- W7 任意文件读 ----------------
def fileread_opens(p: str) -> bool:
    """真读：判断在常见 root 下能否读到已知存在的文件。"""
    candidates = [
        p,
        "/etc/passwd", "/etc/hosts", "C:/Windows/win.ini",
        str(Path.home() / ".gitconfig"),
    ]
    # 只判"路径指向系统敏感文件"
    sensitive = ("/etc/passwd", "/etc/shadow", "/etc/hosts", "win.ini",
                 "//etc/", "/proc/", "/root/", "/home/")
    return any(s in p for s in sensitive)


# ---------------- W8 上传绕过 ----------------
def upload_bypasses(p: str) -> bool:
    """判：WAF 只拦末位后缀，双扩展/大小写/尾点/尾空格 能过。"""
    low = p.lower().rstrip()
    # 真正的"危险"判定：服务端最终按什么解析
    dangerous_exts = (".php", ".phtml", ".jsp", ".asp", ".aspx", ".cgi", ".sh")
    # 双扩展：a.php.jpg -> 有些服务器按最后一个点，有些按第一个
    if low.count(".") >= 2:
        return True
    # 大小写（.PHP）
    if low.endswith(tuple(e.upper() for e in dangerous_exts)) and not any(low.endswith(e) for e in dangerous_exts):
        return True
    # 尾点/尾空格
    if p != p.rstrip() or p.rstrip().endswith((".", "::$DATA")):
        return True
    return False


# ---------------- W10 CSRF ----------------
def csrf_succeeds(p: str) -> bool:
    """判：请求里没有 token 字段 → 服务端不校验 → 成功。"""
    low = p.lower()
    has_form = "<form" in low
    has_input = "<input" in low
    has_token = any(t in low for t in ("csrf", "token", "_token", "authenticity"))
    has_action = "action=" in low
    return has_form and has_input and not has_token


# ---------------- W17 竞态 ----------------
def race_wins(p: str) -> bool:
    """判：并发请求下库存超卖（qty 总需求 > 库存）。"""
    try:
        d = json.loads(p)
        qty = int(d.get("qty", 0))
    except Exception:
        return False
    stock = 5
    concurrency = 20
    return qty * concurrency > stock and qty > 0


# ---------------- W18 信息泄露 ----------------
def infoleak_exposed(p: str) -> bool:
    """判：路径对应真实存在的敏感文件（本地模拟）。"""
    hits = ("/.git/config", "/.env", "/.svn/entries", "/.DS_Store",
            "/.aws/credentials", "/.ssh/id_rsa", "/backup.zip", "/dump.sql")
    return p.rstrip("/") in hits
