# AI 寵物｜顏少波 — Android App（免費路線）

使用者 2026-12-12 拍板：Android APK 直裝、iOS 維持網頁版，不付 Apple/Play 費用。
Capacitor 殼打開線上網頁版不分叉（T-096，v1.1.0 起）：`capacitor.config.json` 的
`server.url` 指向 https://lilim1116.github.io/ai-pet/ ，`www/` 只留離線頁
`offline.html`（沒網路時顯示「需要網路才能玩」），不再複製 `index.html`＋`assets/`。
網頁版更新後玩家不用重裝 App 就看得到新版；原生橋接在根目錄 `index.html`
（網頁版自動 no-op）。雲端登入在 App 內走原生 Google 登入
（@capgo/capacitor-social-login 拿 idToken 再 signInWithCredential），
網頁版照原本 popup/redirect。其他網站連結交給外部瀏覽器，不加 allowNavigation。

- App 名稱「AI 寵物｜顏少波」、直式、圖示用 repo 根 `icon-512.png`（CI 產生 mipmap）
- 返回鍵：先關面板/卡片/步行模式，再離開確認
- Health Connect：只讀步數（manifest 只留 READ_STEPS，其餘健康權限 CI 移除），
  開局徵詢、讀今日步數對帳不雙計、拒絕說明＋退感測
- App 顯示版本＋同步實機版號（index.html 內 native bridge 的 APP_VERSION / SYNC_FIRMWARE）；
  開局查 GitHub Release 新版提示下載覆蓋，存檔保留
- 雲端登入與網頁版同一份存檔（users/{uid}/saves）；匯出/匯入備份照常可用

## 使用者要設的 Secrets（最短清單，一次就好）

在本機產生簽名 keystore（密碼自己保管，不要傳給任何人、不要進 repo）：

    keytool -genkeypair -v -keystore release.keystore -alias aipet \
      -keyalg RSA -keysize 2048 -validity 10000
    base64 -w0 release.keystore   # Windows 用 certutil -encode

到 GitHub repo → Settings → Secrets and variables → Actions，加 4 個：
1. `ANDROID_KEYSTORE_BASE64`：上面 base64 輸出整串
2. `ANDROID_KEYSTORE_PASSWORD`：keystore 密碼
3. `ANDROID_KEY_ALIAS`：`aipet`
4. `ANDROID_KEY_PASSWORD`：key 密碼（可與 keystore 相同）

keystore 檔案務必自己備份：遺失就無法覆蓋更新（要卸載重裝、存檔靠匯出備份救）。

## 建置與發布（主 Muse 推送）

1. 把 `android-app/` 推上 repo，workflow 放 repo 根 `.github/workflows/build-apk.yml`
   （路徑以 repo 根有 `index.html`、`assets/`、`icon-512.png`、`android-app/` 為準；
   不需 `web-demo/`）
2. 先設好上面 4 個 Secrets，再到 Actions 手動跑 Build Android APK 驗證 artifact；
   驗證通過後正式版才打 tag（如 `v1.1.0`），APK 自動上 Release，玩家從 Release 下載
3. 改版：改 index.html 內 APP_VERSION、package.json version 與 build.gradle
   versionCode/versionName，打新 tag。只改網頁版不用重包 App

## 玩家安裝說明

下載 ai-pet.apk → 點開安裝 → 系統問「安裝不明應用程式」允許瀏覽器/檔案管理員 →
裝好開啟，允許 Health Connect 只讀步數（不給也能玩，用感測計步）。
更新：下載新版 APK 直接覆蓋安裝，存檔保留。

## 待真機驗（Android）

APK 能裝能開、覆蓋安裝存檔保留、App 內 Google 登入跳帳號選擇且看到網頁版同一份
雲端存檔、網頁小改動不重裝就看得到、Health Connect 步數照常、關網路開 App 看到
offline 頁不白畫面。

Secrets 已於 2026-12-19 設定完成，CI 重跑驗證 artifact。
secret 修正後重跑（2026-12-19 01:54）。
