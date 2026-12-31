"""Only runs on the test emulator created for this build."""
import json
import os
from pathlib import Path
import re
import subprocess as sp
import time
import xml.etree.ElementTree as ET

if os.environ.get('ANDROID_SERIAL') != 'emulator-5562' or os.environ.get('GITHUB_ACTIONS') != 'true':
    raise SystemExit('CI emulator required')

def adb(*args):
    return sp.check_output(['adb', 'shell', *map(str,args)], timeout=30).decode(errors='replace')

assert adb('getprop','ro.kernel.qemu').strip() == '1'

def screen():
    adb('uiautomator','dump','/sdcard/screen.xml')
    return list(ET.fromstring(adb('cat','/sdcard/screen.xml')).iter('node'))

def capture(name):
    # Public wallpapers on the dedicated disposable CI emulator only.
    root = Path('screenshots')
    root.mkdir(exist_ok=True)
    deadline = time.monotonic() + 52
    while time.monotonic() < deadline:
        nodes = screen()
        photos = [n for n in nodes if n.get('content-desc', '').startswith('Открыть ')]
        missing = [n.get('text', '') for n in nodes if
                   n.get('text', '').startswith(('Открыть фото', 'Загрузка'))]
        if len(photos) >= (12 if name == 'gallery' else 7) and not missing:
            print('PASS loaded previews', name, len(photos), flush=True)
            break
        time.sleep(1)
    else:
        (root / f'{name}-failed.png').write_bytes(sp.check_output(['adb','exec-out','screencap','-p'],timeout=30))
        print(adb('logcat','-d','-s','AllWallpeper:I'), flush=True)
        raise AssertionError((name, len(photos), missing, [n.get('content-desc') for n in nodes if n.get('content-desc')]))
    data = sp.check_output(['adb', 'exec-out', 'screencap', '-p'], timeout=30)
    assert data.startswith(b'\x89PNG\r\n\x1a\n')
    (root / f'{name}.png').write_bytes(data)

def find(*labels, tap=True):
    deadline = time.monotonic() + 65
    labels = [s.casefold() for s in labels]
    seen = []
    while time.monotonic() < deadline:
        try:
            nodes = screen()
        except (sp.SubprocessError, ET.ParseError):
            time.sleep(2)
            continue
        seen = []
        for n in nodes:
            values = [n.get(k,'').casefold() for k in ('text','content-desc','resource-id')]
            if values[0]: seen.append(values[0][:64])
            if n.get('enabled') == 'true' and any(val in labels for val in values):
                x,y,X,Y = map(int,re.findall(r'\d+',n.get('bounds')))
                if tap:
                    adb('input','tap',(x+X)//2,(y+Y)//2)
                print('PASS',labels[0],flush=True)
                return
        time.sleep(2)
    raise AssertionError((labels,seen))

def wallpaper():
    return [line.strip() for line in adb('dumpsys','wallpaper').splitlines()
            if re.search(r'(?i)wallpaperid|mid=|wallpaperdata\{|mwallpaperfile|mcropfile|lastwallpaperid',line)][:8]

def open_preview():
    # On a cold AVD the first tap can be lost while the grid is laid out.
    # Only retry the gallery action, never the confirmation or wallpaper change.
    for attempt in range(3):
        find('Открыть Синие горы', 'Синие горы')
        for _ in range(3):
            time.sleep(1)
            nodes = screen()
            if any(n.get('content-desc') == 'Назад' or n.get('text') in
                   ('Установить обои', 'Попробовать снова') for n in nodes):
                return
        if not any(n.get('content-desc') == 'Открыть Синие горы' for n in nodes):
            raise AssertionError('Gallery and preview both missing')
        print('Still on gallery after tap', attempt + 1, flush=True)
    raise AssertionError('Wallpaper card did not open')

find('Подборки',tap=False)
find('Избранное',tap=False)
capture('gallery')
open_preview()
# Exercise the real filmstrip, the favourite toggle and the crop controls.
photos = json.loads((Path(__file__).resolve().parents[1] / "catalog.json").read_text())["chosen"]
find('Открыть ' + photos[4][2])
find(f'05 / {len(photos):02d}',tap=False)
find('Кадрировать', tap=False)
capture('preview')
find('В избранное')
find('Убрать из избранного')
# The filmstrip keeps the selected thumbnail centred when possible.
find('Открыть ' + photos[2][2])
find('Открыть ' + photos[0][2])
find('Кадрировать')
find('Сбросить')
find('Готово')
find('Установить обои')
find('Главный экран')
print("System before", wallpaper(),flush=True)
find('Установить','android:id/button1')
# Read the numeric system result, independent of any UI activity restarts.
for i in range(30):
    log = adb('logcat','-d','-s','AllWallpeper:I')
    match = re.search(r'Wallpaper IDs (-?\d+) (-?\d+) (-?\d+)',log)
    if match:
        previous, returned, actual = map(int,match.groups())
        print('System after',wallpaper(),flush=True)
        assert returned > 0 and actual == returned and actual != previous, match.groups()
        print('PASS WallpaperManager changed the home wallpaper:',previous,'->',actual,flush=True)
        break
    time.sleep(1)
else:
    print('System after',wallpaper(),flush=True)
    raise AssertionError([n.get('text') for n in screen() if n.get('text')])
