#!/usr/bin/env bash
set -u
echo "=== python"
python3 -V
python3 - <<'PY' 2>&1 | head -3
try:
    import requests, socks
    print("requests", requests.__version__, "pysocks ok")
except Exception as e:
    print("py libs missing:", e)
PY

echo "=== tools"
for t in curl socat iptables tor proxychains4 obfs4proxy python3; do
  p=$(command -v "$t" 2>/dev/null)
  if [ -n "$p" ]; then printf '%-16s %s\n' "$t" "$p"; else printf '%-16s %s\n' "$t" "-"; fi
done

echo "=== tor control port"
printf 'AUTHENTICATE "x"\r\nQUIT\r\n' | timeout 5 socat - TCP:127.0.0.1:9051 2>&1 | head -3

echo "=== tor version"
tor --version 2>/dev/null | head -1

echo "=== wsl ip / dns"
ip -4 addr show | grep -o 'inet [0-9.]*' | head -3
cat /etc/resolv.conf 2>/dev/null | head -3
