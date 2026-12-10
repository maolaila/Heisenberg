#!/usr/bin/env bash
# Fingerprint the shop: headers, title, platform markers, robots, sitemap.
set -u
UA='Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36'
B=https://marutaka-iryo.co.jp

echo "===== 1. response headers"
proxychains4 -q curl -s -D - -o /dev/null -L -m 30 -A "$UA" "$B/" | tr -d '\r'

echo "===== 2. title / generator / platform markers"
proxychains4 -q curl -s -L -m 30 -A "$UA" "$B/" > /tmp/home.html
grep -o -i '<title[^>]*>[^<]*</title>' /tmp/home.html | head -2
grep -o -i '<meta[^>]*name="generator"[^>]*>' /tmp/home.html | head -3
echo "-- markers:"
for k in shopify wp-content woocommerce ec-cube eccube magento make shopify.com cs.cart rakuten futureshop basercms movabletype; do
  n=$(grep -o -i "$k" /tmp/home.html | wc -l)
  [ "$n" -gt 0 ] && echo "  $k: $n"
done
echo "-- forms:"
grep -o -i '<form[^>]*>' /tmp/home.html | head -10
echo "-- input names:"
grep -o -i 'name="[^"]*"' /tmp/home.html | sort -u | head -20

echo "===== 3. robots / sitemap"
for p in /robots.txt /sitemap.xml /sitemap_index.xml; do
  echo "-- $p"
  proxychains4 -q curl -s -L -m 20 -A "$UA" "$B$p" | head -12
done
