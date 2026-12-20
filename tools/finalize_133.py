# -*- coding: utf-8 -*-
"""生成 v1.33 文件清单并打 zip"""
import os, hashlib, zipfile

REL = r'E:/Develop/WorkBuddy/2026-12-05-23-54-00/release'
NAME = 'VillageQoL_v1.33_build27130486'
ROOT = os.path.join(REL, NAME)

# 1) 文件清单
OUT = os.path.join(ROOT, '文件清单.txt')
SKIP = {'文件清单.txt'}
rows = []
for dp, dn, fn in os.walk(ROOT):
    dn.sort()
    for f in fn:
        if f == '文件清单.txt':
            continue
        full = os.path.join(dp, f)
        rel = os.path.relpath(full, ROOT).replace('\\', '/')
        data = open(full, 'rb').read()
        rows.append((rel, len(data), hashlib.sha256(data).hexdigest().upper()))
rows.sort(key=lambda r: r[0])
lines = []
lines.append('静谧田园 QoL Mod 套件 v1.33 文件清单')
lines.append('适用：build 27130486 / village.exe 18,455,560 字节')
lines.append('village.exe SHA-256：3896339434828D0C87F035F78856E9A1BC40206B927E67C22C097732FB4297A2')
lines.append('生成时间：2026-12-20（含实测修正 + 安装器加固重打）')
lines.append('=' * 96)
lines.append('')
lines.append(f'{"文件":<56}{"字节":>9}  SHA-256')
lines.append('-' * 96)
total = 0
for rel, sz, h in rows:
    total += sz
    lines.append(f'{rel:<56}{sz:>9}  {h}')
lines.append('-' * 96)
lines.append(f'共 {len(rows)} 个文件，合计 {total:,} 字节')
lines.append('')
lines.append('说明：')
lines.append('  install.bat          = 一键安装（自动定位游戏目录 / 备份原版 / 旧版让位 / 复制 / 校验）')
lines.append('  uninstall.bat        = 一键卸载（还原原版 steam_api64.dll，可选彻底清理）')
lines.append('  steam_api64.dll      = Mod 加载器（178,176 字节）')
lines.append('  steam_api64_org.dll  = Valve 原版备份（317,080 字节），卸载时用它还原')
lines.append('  _qol_check.ps1       = 安装器辅助：读取 village.exe 头 64KB 的 SHA-256 前 8 字节（tag）做版本校验')
lines.append('  QoL_hot.json         = v1.33 地址热配置（全量键值；必须与 DLL 同版）')
lines.append('  其余 .dll            = 各功能 Mod，放在 Mods\\<名称>\\ 下')
lines.append('')
lines.append('注意：Mods\\ 下的 *.bak_* 文件不属于发布内容；本清单只列正式交付文件。')
open(OUT, 'w', encoding='utf-8', newline='\r\n').write('\n'.join(lines))
print(f'manifest {len(rows)} files {total:,} bytes')

# 2) zip
DST = os.path.join(REL, NAME + '.zip')
files = []
for dp, dn, fn in os.walk(ROOT):
    dn.sort()
    for f in fn:
        full = os.path.join(dp, f)
        rel = os.path.relpath(full, REL).replace('\\', '/')
        files.append((full, rel))
files.sort(key=lambda x: x[1])
if os.path.exists(DST):
    os.remove(DST)
with zipfile.ZipFile(DST, 'w', zipfile.ZIP_DEFLATED, compresslevel=9) as z:
    for full, rel in files:
        z.write(full, rel)
data = open(DST, 'rb').read()
print(f'{len(files)} files -> {os.path.basename(DST)}  {len(data):,} bytes')
print('ZIP SHA-256', hashlib.sha256(data).hexdigest().upper())
