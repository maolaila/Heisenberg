import subprocess
import sys

spawned = 0
try:
    while True:
        subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"])
        spawned += 1
except OSError as e:
    print(f"spawn limit hit after {spawned}: {e}", file=sys.stderr)
    sys.exit(3)
