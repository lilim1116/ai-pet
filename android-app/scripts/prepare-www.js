// T-096：App 改成打開線上網頁版（capacitor.config.json server.url），
// www/ 只留離線頁 offline.html，不再複製 index.html＋assets。
// 網頁版更新後玩家不用重裝 App 就看得到新版；沒網路時顯示 offline.html。
const fs = require('fs');
const path = require('path');
const www = path.join(__dirname, '..', 'www');
fs.mkdirSync(www, { recursive: true });
// 清掉舊版複製進來的遊戲檔，避免 www 還留著舊 index.html/assets
for (const f of ['index.html', 'manifest.webmanifest', 'icon-192.png',
                 'icon-512.png', 'apple-touch-icon.png']) {
  fs.rmSync(path.join(www, f), { force: true });
}
fs.rmSync(path.join(www, 'assets'), { recursive: true, force: true });
const offline = `<!DOCTYPE html>
<html lang="zh-Hant">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<title>AI 寵物｜顏少波</title>
<style>
  body{margin:0;min-height:100dvh;display:flex;align-items:center;justify-content:center;
    background:#2e2118;color:#fffaf0;font-family:system-ui,-apple-system,"Noto Sans TC",sans-serif;
    text-align:center;padding:24px;box-sizing:border-box}
  h1{font-size:22px;margin:0 0 12px}
  p{font-size:16px;line-height:1.7;margin:0}
</style>
</head>
<body>
<div>
  <h1>需要網路才能玩</h1>
  <p>連上網再打開，少波在等你。</p>
</div>
</body>
</html>
`;
fs.writeFileSync(path.join(www, 'offline.html'), offline);
console.log('www/ 已更新：只留 offline.html（App 打開線上網頁版）');
