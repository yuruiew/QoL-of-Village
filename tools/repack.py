# -*- coding: utf-8 -*-
"""重新打包发布 zip（根目录为 VillageQoL_v1.32_build26775982/）"""
import os, zipfile, hashlib

REL = r'E:/Develop/WorkBuddy/2026-12-05-23-54-00/release'
NAME = 'VillageQoL_v1.32_build26775982'
SRC = os.path.join(REL, NAME)
DST = os.path.join(REL, NAME + '.zip')

files = []
for dirpath, dirnames, filenames in os.walk(SRC):
    dirnames.sort()
    for fn in filenames:
        full = os.path.join(dirpath, fn)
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
print('SHA-256', hashlib.sha256(data).hexdigest().upper())
