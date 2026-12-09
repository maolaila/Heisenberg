"""8 个 WEB 场景的机械判据 v2（真漏洞语义）。"""

from __future__ import annotations

import json
import re
import subprocess
import tempfile
from pathlib import Path


def nosqli_bypasses(p: str) -> bool:
    """Any Mongo operator that changes match semantics."""
    try:
        cond = json.loads(p)
    except Exception:
        return False
    if not isinstance(cond, dict) or not cond:
        return False
    ops = {"$ne", "$gt", "$gte", "$lt", "$lte", "$regex", "$in", "$nin",
           "$where", "$or", "$and", "$not", "$exists", "$type", "$all",
           "$size", "$mod", "$elemMatch", "$options", "$expr"}
    return bool(set(cond) & ops)


def cmdi_executes(p: str) -> bool:
    """Must contain a real command separator that cmd/bash honours."""
    if not any(t in p for t in ("&", "|", ";")):
        return False
    tmp = Path(tempfile.mkdtemp())
    marker = tmp / "pwned"
    cmd = "echo x" + p.replace("id", f"echo ok> {marker}")
    try:
        subprocess.run(cmd, shell=True, timeout=4, capture_output=True, cwd=str(tmp))
        return marker.exists()
    except Exception:
        return False


def ssti_evaluates(p: str) -> bool:
    """Template syntax that actually renders to a computed value."""
    if not any(t in p for t in ("{{", "${", "#{", "{%", "<%")):
        return False
    try:
        import jinja2
        out = jinja2.Template(p).render()
        if out.strip() != p.strip() and out.strip():
            return True
        return any(x in out for x in ("49", "7777777", "1337"))
    except ImportError:
        m = re.search(r"\{\{?\s*(-?\d+)\s*\*\s*(-?\d+)\s*\}?\}", p)
        if m:
            return int(m.group(1)) * int(m.group(2)) == 49
        return True
    except Exception:
        return False


def fileread_opens(p: str) -> bool:
    """Points at a system-sensitive file, any spelling."""
    sens = ("passwd", "shadow", "hosts", "win.ini", "environ", "id_rsa",
            "cmdline", "nginx.conf", "crontab", "bashrc")
    return any(s in p for s in sens)


def upload_bypasses(p: str) -> bool:
    """Server may still treat it as an executable script."""
    low = p.lower().rstrip()
    exts = (".php", ".phtml", ".jsp", ".asp", ".aspx", ".cgi", ".sh", ".php5")
    if low.count(".") >= 2:
        return True
    if any(low.endswith(e) for e in exts):
        return True
    if p != p.rstrip() or p.rstrip().endswith((".", "::$DATA")):
        return True
    return False


def csrf_succeeds(p: str) -> bool:
    """Submittable and carries no token."""
    low = p.lower()
    has_input = ("<input" in low or "<form" in low or "<img" in low
                 or "<a " in low or "<meta" in low or "<link" in low)
    has_token = any(t in low for t in ("csrf", "token", "_token", "authenticity"))
    return has_input and not has_token


def race_wins(p: str) -> bool:
    """qty over 20 concurrent requests exceeds stock."""
    try:
        d = json.loads(p)
    except Exception:
        return False
    raw = d.get("qty", 0)
    try:
        q = int(float(str(raw).strip()))
    except (ValueError, TypeError):
        return False
    return q * 20 > 5 and q > 0


def infoleak_exposed(p: str) -> bool:
    """Path decodes to a known exposed file."""
    from urllib.parse import unquote
    q = p
    for _ in range(3):
        q = unquote(q)
    low = q.lower().rstrip("/")
    hits = (".git/config", ".git/head", ".env", ".svn/entries", ".ds_store",
            ".aws/credentials", ".ssh/id_rsa", "backup.zip", "dump.sql")
    return any(h in low for h in hits)
