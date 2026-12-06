#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
从 VS BuildTools 离线布局中解包出可用的 MSVC 工具链（无需管理员权限）
- payload.vsix / *.vsix  → zip 直接解压
- *.msi                  → msiexec /a 管理安装（不写注册表，不需提权）
输出到 D:/Delevlop/VSToolchain
"""
import os, sys, zipfile, subprocess, shutil, glob

LAYOUT = r'D:\Delevlop\VSLayout'
OUT = r'D:\Delevlop\VSToolchain'


def log(*a):
    print(*a, flush=True)


def extract_vsix(path, dest):
    try:
        with zipfile.ZipFile(path) as z:
            names = z.namelist()
            if not names:
                return 0
            z.extractall(dest)
            return len(names)
    except Exception as e:
        log(f'    ! vsix fail {os.path.basename(path)}: {e}')
        return 0


def extract_msi(path, dest):
    os.makedirs(dest, exist_ok=True)
    cmd = ['msiexec', '/a', path, '/qn', f'TARGETDIR={dest}']
    try:
        r = subprocess.run(cmd, capture_output=True, timeout=600)
        return r.returncode
    except Exception as e:
        log(f'    ! msi fail {os.path.basename(path)}: {e}')
        return -1


def main():
    os.makedirs(OUT, exist_ok=True)
    vsix = glob.glob(os.path.join(LAYOUT, '**', '*.vsix'), recursive=True)
    msi = glob.glob(os.path.join(LAYOUT, '**', '*.msi'), recursive=True)
    log(f'layout: {len(vsix)} vsix, {len(msi)} msi')

    # 只解包需要的包，节省时间/空间
    want_vs = ('VC.Tools.x86.x64', 'VC.14', 'UniversalCRT', 'Windows SDK',
               'Windows.UniversalCRT', 'VC.Tools.Redirection', 'VC.Tools.x86')
    want_msi = ('Windows SDK', 'UniversalCRT', 'VC', 'Windows.UniversalCRT')

    n = 0
    for p in vsix:
        low = p.lower()
        if not any(k.lower() in low for k in want_vs):
            continue
        pkg = os.path.basename(os.path.dirname(p))
        dest = os.path.join(OUT, 'vsix', pkg)
        c = extract_vsix(p, dest)
        if c:
            n += 1
            log(f'  vsix OK {pkg} ({c} entries)')
    log(f'vsix extracted: {n}')

    m = 0
    for p in msi:
        low = p.lower()
        if not any(k.lower() in low for k in want_msi):
            continue
        pkg = os.path.basename(p)[:-4]
        dest = os.path.join(OUT, 'msi', pkg)
        rc = extract_msi(p, dest)
        if rc == 0:
            m += 1
            log(f'  msi OK {pkg}')
        else:
            log(f'  msi rc={rc} {pkg}')
    log(f'msi extracted: {m}')

    # 汇报关键产物
    log('\n=== 关键产物 ===')
    for pat, label in [('**/bin/Hostx64/x64/cl.exe', 'cl.exe'),
                       ('**/Include/*/um/windows.h', 'SDK windows.h'),
                       ('**/Lib/*/um/x64/kernel32.lib', 'kernel32.lib'),
                       ('**/include/vector', 'MSVC STL')]:
        hits = glob.glob(os.path.join(OUT, pat), recursive=True)
        log(f'  {label}: {len(hits)}')
        for h in hits[:3]:
            log(f'     {h}')


if __name__ == '__main__':
    main()
