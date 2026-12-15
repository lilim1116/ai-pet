#!/bin/sh
# 實機包交付前檢查（不燒錄；build/燒錄由持有 build 樹與 ESP-IDF 的一方執行）
# 用法: ./build-device.sh <merged目錄>
set -eu
PKG="${1:?usage: build-device.sh <merged-dir>}"
for f in pet_app.cc pet_ui.cc pet_spot_defs.h; do
  find "$PKG" -name "$f" | grep -q . || echo "WARN 缺橋接層 $f（非可燒錄包，parity-report 須明列待接清單）"
done
command -v idf.py >/dev/null 2>&1 || echo "WARN 本機無 ESP-IDF，build/燒錄交持有工具鏈一方"
grep -c '^PASS' "$PKG/merged-tests.log" 2>/dev/null || echo "WARN 缺 merged-tests.log"
test -f "$PKG/parity-report.md" || echo "WARN 缺 parity-report.md（T-004 起每包必填，補法見 README）"
echo "build-device checks done: $PKG"
