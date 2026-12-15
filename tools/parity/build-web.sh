#!/bin/sh
# 網頁包交付前檢查（不推送；推送由推送台執行）
# 用法: ./build-web.sh <包目錄>
set -eu
PKG="${1:?usage: build-web.sh <pkg-dir>}"
python3 "$(dirname "$0")/contract_tests.py" "$PKG"
test -f "$PKG/parity-report.md" || { echo "FAIL 缺 parity-report.md（用 parity-report-template.md 填）"; exit 1; }
echo "build-web checks OK: $PKG（推送清單須含 index.html + CHANGELOG.md，assets 未內嵌者一併列）"
