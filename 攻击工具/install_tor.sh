#!/bin/bash
set -e
export DEBIAN_FRONTEND=noninteractive
apt-get install -y tor proxychains4 curl iproute2 net-tools dnsutils socat \
  python3-pip macchanger iptables >/dev/null 2>&1
echo "== installed"
for t in tor proxychains4 curl ip socat dig; do
  printf '%-14s' "$t"; command -v "$t" || echo MISSING
done
