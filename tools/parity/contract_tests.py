#!/usr/bin/env python3
"""AI 寵物網頁包契約測試。用法: python3 contract_tests.py <包目錄或index.html> [--changelog PATH]
exit 0 全過；1 有 FAIL。只讀不寫。"""
import os, re, subprocess, sys, tempfile

def main():
    if len(sys.argv) < 2:
        print("usage: contract_tests.py <dir|index.html>"); return 2
    target = sys.argv[1]
    pkg = target if os.path.isdir(target) else os.path.dirname(os.path.abspath(target))
    index = os.path.join(pkg, "index.html") if os.path.isdir(target) else target
    s = open(index, encoding="utf-8", errors="ignore").read()
    results = []
    def ck(name, ok, detail=""):
        results.append(ok); print(("PASS " if ok else "FAIL ") + name + (f" | {detail}" if detail else ""))
    ck("reached_city 真縣市非band", "reached_city:'band'" not in s and 'reached_city:"band"' not in s)
    ck("版權頁尾", "© 2026 鹿丸子" in s)
    ck("GA ID", "G-P4VEH7E6MJ" in s)
    ck("無dev206", "dev206" not in s)
    # assets 引用須內嵌(__ASSETS__/具名常數)或隨包檔案存在且推送清單有列
    refs = sorted(set(re.findall(r"A\('assets/([A-Za-z0-9_./-]+)'\)", s)))
    missing = []
    for r in refs:
        if f"assets/{r}" in s.split("function A(")[0]:  # 內嵌鍵在前段
            continue
        if not os.path.exists(os.path.join(pkg, "assets", r)):
            missing.append(r)
    ck("assets引用可解析", not missing, "missing=" + ",".join(missing[:8]))
    dyn = re.findall(r"A\('assets/([A-Za-z0-9_]+)'\+", s)
    dyn_missing = [d for d in dyn if f"assets/{d}" not in s.split("function A(")[0]]
    ck("動態assets前綴已內嵌", not dyn_missing,
       "未內嵌前綴=" + ",".join(dyn_missing) + "（單推index會破圖，須內嵌或連assets一起推）" if dyn_missing else "")
    cl = os.path.join(pkg, "CHANGELOG.md")
    ck("CHANGELOG存在且非空殼", os.path.exists(cl) and os.path.getsize(cl) > 500,
       f"{os.path.getsize(cl)}B" if os.path.exists(cl) else "missing")
    scripts = re.findall(r"<script(?![^>]*src)[^>]*>(.*?)</script>", s, re.S)
    bad = 0
    for sc in scripts:
        with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False) as f:
            f.write(sc); path = f.name
        r = subprocess.run(["node", "--check", path], capture_output=True)
        os.unlink(path)
        bad += (r.returncode != 0)
    ck(f"inline script語法({len(scripts)}段)", bad == 0, f"bad={bad}")
    print(f"contract tests: {sum(results)} PASS / {len(results)-sum(results)} FAIL")
    return 0 if all(results) else 1

if __name__ == "__main__":
    sys.exit(main())
