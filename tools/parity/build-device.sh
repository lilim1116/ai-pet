#!/bin/sh
# 實機包交付前檢查（不燒錄；build/燒錄由持有 build 樹與 ESP-IDF 的一方執行）
# 用法: ./build-device.sh <merged目錄>
# 退出碼: 0=檢查全過; 1=檢查失敗（缺橋接層/測試紀錄/parity-report，或測試有 FAIL）; 2=用法錯誤
# 本機無 ESP-IDF 只 WARN 不擋（工具鏈不在本機不等於包有問題，build 交持有工具鏈一方）。
set -eu
PKG="${1:?usage: build-device.sh <merged-dir>}"
[ -d "$PKG" ] || { echo "FAIL 不是目錄: $PKG"; exit 2; }
fail=0
for f in pet_app.cc pet_ui.cc pet_spot_defs.h; do
  if ! find "$PKG" -name "$f" | grep -q .; then
    echo "FAIL 缺橋接層 $f（非可燒錄包，parity-report 須明列待接清單）"
    fail=1
  fi
done
command -v idf.py >/dev/null 2>&1 || echo "WARN 本機無 ESP-IDF，build/燒錄交持有工具鏈一方"
if [ -f "$PKG/merged-tests.log" ]; then
  echo "merged-tests.log PASS 數: $(grep -c '^PASS' "$PKG/merged-tests.log" || true)"
  if grep -q '^FAIL' "$PKG/merged-tests.log"; then
    echo "FAIL merged-tests.log 有 FAIL:"
    grep '^FAIL' "$PKG/merged-tests.log"
    fail=1
  fi
else
  echo "FAIL 缺 merged-tests.log"
  fail=1
fi
if [ ! -f "$PKG/parity-report.md" ]; then
  echo "FAIL 缺 parity-report.md（T-004 起每包必填，補法見 README）"
  fail=1
fi
if [ "$fail" -ne 0 ]; then
  echo "build-device checks FAILED: $PKG"
  exit 1
fi
echo "build-device checks done: $PKG"
