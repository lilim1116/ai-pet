#!/usr/bin/env python3
"""CI 用：cap sync 後修 AndroidManifest（直式、只留 READ_STEPS、隱私說明入口）
與產生圖示。只在 GitHub Actions 執行。"""
import os, re, sys
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
MANIFEST = os.path.join(ROOT, 'android/app/src/main/AndroidManifest.xml')
s = open(MANIFEST, encoding='utf-8').read()

# 只讀步數：移除外掛帶入的其他健康權限（WRITE_* 與步數以外的 READ_*）
keep = 'android.permission.health.READ_STEPS'
removes = []
for perm in re.findall(r'android\.permission\.health\.[A-Z_]+', s):
    if perm != keep and perm not in removes:
        removes.append(perm)
extra = ['android.permission.health.WRITE_STEPS',
         'android.permission.health.READ_DISTANCE',
         'android.permission.health.WRITE_DISTANCE',
         'android.permission.health.READ_ACTIVE_CALORIES_BURNED',
         'android.permission.health.WRITE_ACTIVE_CALORIES_BURNED',
         'android.permission.health.READ_HEART_RATE',
         'android.permission.health.WRITE_HEART_RATE',
         'android.permission.health.READ_WEIGHT',
         'android.permission.health.WRITE_WEIGHT',
         'android.permission.health.READ_SLEEP',
         'android.permission.health.WRITE_SLEEP',
         'android.permission.health.READ_RESPIRATORY_RATE',
         'android.permission.health.WRITE_RESPIRATORY_RATE',
         'android.permission.health.READ_OXYGEN_SATURATION',
         'android.permission.health.WRITE_OXYGEN_SATURATION',
         'android.permission.health.READ_RESTING_HEART_RATE',
         'android.permission.health.WRITE_RESTING_HEART_RATE',
         'android.permission.health.READ_HEART_RATE_VARIABILITY',
         'android.permission.health.WRITE_HEART_RATE_VARIABILITY']
for perm in extra:
    if perm not in removes:
        removes.append(perm)
block = ''.join(
    f'    <uses-permission android:name="{p}" tools:node="remove" />\n'
    for p in removes)
if 'tools:node="remove"' not in s:
    s = s.replace('</manifest>', block + '</manifest>')
if 'xmlns:tools' not in s:
    s = s.replace('<manifest ', '<manifest xmlns:tools="http://schemas.android.com/tools" ', 1)
if keep not in s:
    s = s.replace('</manifest>',
        f'    <uses-permission android:name="{keep}" />\n</manifest>')

# 直式鎖定
if 'screenOrientation' not in s:
    s = re.sub(r'(<activity[^>]*android:name="\.MainActivity")',
               r'\1 android:screenOrientation="portrait"', s, count=1)

# Health Connect 隱私說明入口（VIEW_PERMISSION_USAGE）
if 'VIEW_PERMISSION_USAGE' not in s:
    s = s.replace('</activity>', '''            <intent-filter>
                <action android:name="android.intent.action.VIEW_PERMISSION_USAGE" />
                <category android:name="android.intent.category.HEALTH_PERMISSIONS" />
            </intent-filter>
        </activity>''', 1)
open(MANIFEST, 'w', encoding='utf-8').write(s)
print('manifest patched')

# 圖示：repo 根 icon-512.png -> mipmap 各尺寸（前景圖）
try:
    from PIL import Image
    src = os.path.join(ROOT, '..', 'icon-512.png')  # T-087: repo 根 icon-512.png
    im = Image.open(src).convert('RGBA')
    sizes = {'mipmap-mdpi':48, 'mipmap-hdpi':72, 'mipmap-xhdpi':96,
             'mipmap-xxhdpi':144, 'mipmap-xxxhdpi':192}
    for folder, size in sizes.items():
        d = os.path.join(ROOT, 'android/app/src/main/res', folder)
        os.makedirs(d, exist_ok=True)
        im.resize((size, size), Image.LANCZOS).save(
            os.path.join(d, 'ic_launcher.png'))
        im.resize((size, size), Image.LANCZOS).save(
            os.path.join(d, 'ic_launcher_round.png'))
        fg = int(size * 2.25)
        im.resize((fg, fg), Image.LANCZOS).save(
            os.path.join(d, 'ic_launcher_foreground.png'))
    print('icons generated')
except Exception as e:
    print('icon generation skipped:', e)
