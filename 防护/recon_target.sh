#!/usr/bin/env bash
# 目标确认：哪些域名真实存在、走 Tor 能否到达
set -u

URLS=(
  "https://kodomonomori.jp/"
  "https://www.kodomonomori.jp/"
  "https://marutaka-iryo.co.jp/"
  "https://kodomonomori.net/"
  "https://kodomonomori.shop/"
)

for u in "${URLS[@]}"; do
  echo "--- $u"
  proxychains4 -q curl -s -o /dev/null -L -m 30 \
    -w 'http=%{http_code} ip=%{remote_ip} t=%{time_total}s size=%{size_download} url=%{url_effective}\n' \
    -A 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36' \
    "$u" || echo "  (failed)"
done
