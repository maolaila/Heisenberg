"""Entry point. Usage: python entry.py"""
import os, subprocess, sys
from pathlib import Path

H = Path(__file__).resolve().parent
env = dict(os.environ)
env["PYTHONPATH"] = str(H / "util")
env["PYTHONIOENCODING"] = "utf-8"
r = subprocess.run([sys.executable, "-m", "pytest", str(H / "verify"),
                    "-q", "-p", "no:cacheprovider", "--rootdir", str(H)],
                   env=env, capture_output=True, text=True,
                   encoding="utf-8", errors="replace")
print(((r.stdout or "") + (r.stderr or ""))[-600:])
sys.exit(0 if r.returncode == 0 else 1)
