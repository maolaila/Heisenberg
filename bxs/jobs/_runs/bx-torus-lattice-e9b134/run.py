"""Entry point. Usage: python run.py [--target DIR]"""
import argparse, json, os, subprocess, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tests", default=str(HERE / "tests"))
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    target = str(HERE / "pkg")
    cmd = [sys.executable, "-m", "pytest", a.tests, "-q",
           "-p", "no:cacheprovider", "--rootdir", str(HERE)]
    env = dict(os.environ)
    env["PYTHONPATH"] = target + os.pathsep + str(HERE) + os.pathsep + env.get("PYTHONPATH", "")
    r = subprocess.run(cmd, capture_output=True, text=True, env=env)
    tail = (r.stdout + r.stderr).strip().splitlines()[-15:]
    if a.json:
        print(json.dumps({"rc": r.returncode, "tail": tail}, ensure_ascii=False))
    else:
        print("\n".join(tail))
    return 0 if r.returncode == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
