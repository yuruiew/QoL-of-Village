# -*- coding: utf-8 -*-
"""重新生成发布包文件清单（含 SHA-256）"""
import os, hashlib

ROOT = r'E:/Develop/WorkBuddy/2026-12-05-23-54-00/release/VillageQoL_v1.32_build26775982'
OUT = os.path.join(ROOT, '文件清单.txt')
SKIP = {'文件清单.txt'}

rows = []
for dirpath, dirnames, filenames in os.walk(ROOT):
    dirnames.sort()
    for fn in filenames:
        full = os.path.join(dirpath, fn)
        rel = os.path.relpath(full, ROOT).replace('\\', '/')
        if rel in SKIP:
            continue
        data = open(full, 'rb').read()
        rows.append((rel, len(data), hashlib.sha256(data).hexdigest().upper()))

rows.sort(key=lambda r: r[0])

lines = []
lines.append('静谧田园 QoL Mod 套件 v1.32 文件清单')
lines.append('适用：build 26775982 / village.exe 18,455,560 字节')
lines.append('生成时间：2026-12-06')
lines.append('=' * 96)
lines.append('')
lines.append(f'{"文件":<52}{"字节":>9}  SHA-256')
lines.append('-' * 96)
total = 0
for rel, size, h in rows:
    total += size
    lines.append(f'{rel:<52}{size:>9}  {h}')
lines.append('-' * 96)
lines.append(f'共 {len(rows)} 个文件，合计 {total:,} 字节')
lines.append('')
lines.append('说明：')
lines.append('  install.bat          = 一键安装（自动定位游戏目录 / 备份原版 / 旧版让位 / 复制 / 校验）')
lines.append('  uninstall.bat        = 一键卸载（还原原版 steam_api64.dll，可选彻底清理）')
lines.append('  steam_api64.dll      = Mod 加载器（178,176 字节）')
lines.append('  steam_api64_org.dll  = Valve 原版备份（317,080 字节），卸载时用它还原')
lines.append('  其余 .dll            = 各功能 Mod，放在 Mods\\<名称>\\ 下')
lines.append('')
lines.append('注意：Mods\\ 下的 *.bak_* 文件不属于发布内容；本清单只列正式交付文件。')

open(OUT, 'w', encoding='utf-8', newline='\r\n').write('\n'.join(lines))
print(f'{len(rows)} files, {total:,} bytes -> 文件清单.txt')
