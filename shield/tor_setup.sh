#!/usr/bin/env bash
# 重建 Tor 配置：固定 control cookie 路径 + 短电路寿命，重启并验证。
set -u

mkdir -p /var/lib/tor-bxs /run/tor-bxs
# 以 root 运行（自定义 torrc 里没写 User），所以目录也要归 root
chown -R root:root /var/lib/tor-bxs /run/tor-bxs 2>/dev/null || true
chmod 700 /var/lib/tor-bxs /run/tor-bxs
touch /var/log/tor-bxs.log

cat > /etc/tor/torrc.bxs <<'EOF'
SocksPort 127.0.0.1:9050
ControlPort 127.0.0.1:9051
CookieAuthentication 1
CookieAuthFile /run/tor-bxs/control.authcookie
CookieAuthFileGroupReadable 1
DataDirectory /var/lib/tor-bxs
NewCircuitPeriod 30
MaxCircuitDirtiness 30
NumEntryGuards 2
UseBridges 0
Log notice file /var/log/tor-bxs.log
EOF

chown root:root /etc/tor/torrc.bxs 2>/dev/null || true

pkill -f '^tor ' 2>/dev/null
pkill -x tor 2>/dev/null
sleep 2

nohup tor -f /etc/tor/torrc.bxs > /tmp/tor-bxs.out 2>&1 &
sleep 30

echo "=== bootstrapped?"
grep -c 'Bootstrapped 100' /var/log/tor-bxs.log 2>/dev/null || echo 0
tail -3 /var/log/tor-bxs.log 2>/dev/null

echo "=== cookie"
ls -l /run/tor-bxs/control.authcookie 2>/dev/null || echo "NO COOKIE"

echo "=== exit ip"
proxychains4 -q curl -s -m 40 https://api.ipify.org; echo
