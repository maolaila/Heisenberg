#!/usr/bin/env bash
set -u
echo "=== try apt"
apt-get install -y python3-brotli > /tmp/aptbr.log 2>&1
echo "apt rc=$?"
tail -3 /tmp/aptbr.log

if python3 -c 'import brotli' 2>/dev/null; then
  echo "brotli OK via apt"
  exit 0
fi

echo "=== try pip"
pip3 install --break-system-packages brotli > /tmp/pipbr.log 2>&1
echo "pip rc=$?"
tail -3 /tmp/pipbr.log

python3 - <<'PY'
try:
    import brotli
    print("brotli OK:", brotli.__file__)
except Exception as e:
    print("brotli FAILED:", e)
PY
