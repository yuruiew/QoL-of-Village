#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
用解包出来的 MSVC 工具链直接编译 QoL mod（不依赖 msbuild / 不写注册表）
用法: python work/build.py [mod名...]
"""
import os, sys, glob, subprocess, shutil, time

TC = r'D:\Delevlop\VSToolchain'
SRC = r'E:/Develop/WorkBuddy/2026-12-05-23-54-00/qol/build/src'
OUT = r'E:/Develop/WorkBuddy/2026-12-05-23-54-00/qol/build/out'

MODS = {
    'AutoFish':         ('AutoFish',         'autofish'),
    'AutoPet':          ('AutoPet',          'autopet'),
    'BirthdayReminder': ('BirthdayReminder', 'birthdayreminder'),
    'MineHelper':       ('MineHelper',       'minehelper'),
    'MonsterMark':      ('MonsterMark',      'monstermark'),
    'HuntOneShot':      ('HuntOneShot',      'huntoneshot'),
    'SaveGuard':        ('SaveGuard',        'saveguard'),
    'ModManager':       ('ModManager',       'modmanager'),
    'Scarecrow':        ('Scarecrow',        'scarecrow'),
}


def find_toolchain():
    def one(pat):
        h = glob.glob(os.path.join(TC, pat), recursive=True)
        return h[0] if h else None

    cl = one('**/bin/Hostx64/x64/cl.exe')
    if not cl:
        return None
    msvc_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(cl))))
    # msvc_root = .../VC/Tools/MSVC/<ver>
    inc_msvc = os.path.join(msvc_root, 'include')
    lib_msvc = os.path.join(msvc_root, 'lib', 'x64')

    sdk_inc_root = os.path.join(TC, 'sdk', 'Include', '10.0.26100.0')
    if not os.path.isdir(sdk_inc_root):
        g = glob.glob(os.path.join(TC, 'sdk', 'Include', '*'))
        sdk_inc_root = g[0] if g else None
    sdk_lib_root = os.path.join(TC, 'sdk', 'Lib', '10.0.26100.0')
    if not os.path.isdir(sdk_lib_root):
        g = glob.glob(os.path.join(TC, 'sdk', 'Lib', '*'))
        sdk_lib_root = g[0] if g else None

    return dict(cl=cl, msvc=msvc_root, inc_msvc=inc_msvc, lib_msvc=lib_msvc,
                sdk_inc=sdk_inc_root, sdk_lib=sdk_lib_root,
                bin=os.path.dirname(cl))


def build(mod, tc):
    d, name = MODS[mod]
    mod_dir = os.path.join(SRC, d)
    cpps = glob.glob(os.path.join(mod_dir, '*.cpp'))
    shared = glob.glob(os.path.join(SRC, 'QoL_Shared', '*.cpp'))
    objdir = os.path.join(OUT, 'obj', mod)
    os.makedirs(objdir, exist_ok=True)
    os.makedirs(OUT, exist_ok=True)

    incs = [tc['inc_msvc'], os.path.join(SRC, 'QoL_Shared')]
    for sub in ('ucrt', 'um', 'shared', 'winrt'):
        p = os.path.join(tc['sdk_inc'], sub)
        if os.path.isdir(p):
            incs.append(p)
    libs = [tc['lib_msvc']]
    for sub in ('ucrt/x64', 'um/x64'):
        p = os.path.join(tc['sdk_lib'], sub)
        if os.path.isdir(p):
            libs.append(p)

    env = dict(os.environ)
    env['PATH'] = tc['bin'] + ';' + env.get('PATH', '')
    env['INCLUDE'] = ';'.join(incs)
    env['LIB'] = ';'.join(libs)
    # 去掉重复大小写代理变量，避免 .NET/子进程异常
    for k in ('http_proxy', 'https_proxy', 'no_proxy'):
        env.pop(k, None)

    outdll = os.path.join(OUT, name + '.dll')
    cmd = [tc['cl'], '/nologo', '/LD', '/std:c++17', '/EHsc', '/MD', '/O2',
           '/utf-8', '/W3', '/D_CRT_SECURE_NO_WARNINGS', '/DNOMINMAX',
           '/DWIN32_LEAN_AND_MEAN', '/D_WINDOWS', '/D_USRDLL',
           '/Fo' + objdir + os.sep,
           '/Fe:' + outdll]
    cmd += cpps + shared
    cmd += ['/link', '/SUBSYSTEM:WINDOWS', '/MACHINE:X64',
            'user32.lib', 'psapi.lib', 'gdi32.lib', 'bcrypt.lib',
            'advapi32.lib', 'shell32.lib', 'ole32.lib']

    t0 = time.time()
    r = subprocess.run(cmd, cwd=mod_dir, env=env, capture_output=True, text=True,
                       errors='replace')
    dt = time.time() - t0
    ok = os.path.exists(outdll) and r.returncode == 0
    print(f'=== {mod} ({name}.dll) rc={r.returncode} {dt:.1f}s '
          f'{"OK" if ok else "FAILED"}')
    if not ok:
        tail = (r.stdout or '')[-3000:]
        print(tail)
        print((r.stderr or '')[-1500:])
    else:
        sz = os.path.getsize(outdll)
        print(f'    size={sz}')
        warn = [l for l in (r.stdout or '').split('\n') if 'warning' in l.lower()]
        if warn:
            print(f'    warnings: {len(warn)} (前3条)')
            for l in warn[:3]:
                print('      ', l.strip()[:150])
    return ok


if __name__ == '__main__':
    tc = find_toolchain()
    if not tc:
        print('!! 未找到 cl.exe，先运行 work/extract_vs.py')
        print('   搜索路径:', TC)
        sys.exit(1)
    print('toolchain:')
    for k, v in tc.items():
        print(f'  {k}: {v}')
    targets = sys.argv[1:] or list(MODS)
    res = {}
    for m in targets:
        if m not in MODS:
            print('未知 mod:', m)
            continue
        res[m] = build(m, tc)
    print('\n=== 汇总 ===')
    for k, v in res.items():
        print(f'  {"OK  " if v else "FAIL"} {k}')
