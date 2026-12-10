#!/usr/bin/env bash
set -u
echo "=== cookie location"
ls -l /run/tor/control.authcookie /var/run/tor/control.authcookie 2>/dev/null

COOKIE=/run/tor/control.authcookie
[ -f "$COOKIE" ] || COOKIE=/var/run/tor/control.authcookie
echo "using $COOKIE"

ip() { proxychains4 -q curl -s -m 30 https://api.ipify.org; }

echo "=== auth + newnym x3 (each followed by exit-ip)"
for i in 1 2 3; do
  # cookie auth: hex-encode the cookie
  HEX=$(xxd -p "$COOKIE" | tr -d '\n')
  printf 'AUTHENTICATE %s\r\nSIGNAL NEWNYM\r\nQUIT\r\n' "$HEX" \
    | timeout 6 socat - TCP:127.0.0.1:9051 > /tmp/ctl.$i 2>&1
  head -2 /tmp/ctl.$i | tr -d '\r'
  sleep 6
  echo "  exit_ip[$i] = $(ip)"
done
