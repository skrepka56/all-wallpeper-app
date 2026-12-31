"""Only runs on the test emulator created for this build."""
import os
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
    return [line.strip() for line in adb('dumpsys','wallpaper').splitlines() if 'wallpaperid' in line.casefold() or 'mwallpaperid' in line.casefold()]

find('Синие горы','Открыть Синие горы')
find('Установить обои')
find('Главный экран')
before = wallpaper()
find('Установить','android:id/button1')
time.sleep(3)
after = wallpaper()
if not after or after == before:
    find('Обои установлены',tap=False)
print('PASS Android wallpaper set:',before,'->',after,flush=True)
