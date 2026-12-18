// T-087：把 repo 根的現行網頁版（index.html + assets/）複製進 www，不分叉、不需 web-demo。
// 現行 index.html 已含 native bridge（Capacitor/Health Connect，網頁版自動 no-op），
// 且部分圖片走外置 assets/ 相對路徑，所以 assets/ 必須整包跟進 www/assets/。
const fs = require('fs');
const path = require('path');
const repoRoot = path.join(__dirname, '..', '..');
const www = path.join(__dirname, '..', 'www');
const indexSrc = path.join(repoRoot, 'index.html');
const assetsSrc = path.join(repoRoot, 'assets');
if (!fs.existsSync(indexSrc)) {
  console.error('找不到 repo 根 index.html：' + indexSrc);
  process.exit(1);
}
if (!fs.existsSync(assetsSrc)) {
  console.error('找不到 repo 根 assets/：' + assetsSrc);
  process.exit(1);
}
fs.mkdirSync(www, { recursive: true });
fs.copyFileSync(indexSrc, path.join(www, 'index.html'));
fs.cpSync(assetsSrc, path.join(www, 'assets'), { recursive: true });
// index.html <head> 引用的根目錄檔案（有才複製，缺了不擋建置）
for (const f of ['manifest.webmanifest', 'icon-192.png', 'icon-512.png', 'apple-touch-icon.png']) {
  const src = path.join(repoRoot, f);
  if (fs.existsSync(src)) fs.copyFileSync(src, path.join(www, f));
}
const html = fs.readFileSync(path.join(www, 'index.html'), 'utf8');
if (!html.includes('Capacitor')) {
  console.warn('警告：index.html 未偵測到 Capacitor native bridge，Health Connect/返回鍵可能不生效');
}
console.log('www/ 已更新：index.html ' + fs.statSync(path.join(www, 'index.html')).size + ' bytes + assets/');
