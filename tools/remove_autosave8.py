# -*- coding: utf-8 -*-
"""移除游戏误触自动生成的 save.008（id 8），恢复列表到 6 个槽位块（1,2,3,4,5,7）"""
import struct, sys, shutil, time, os, hashlib
from pathlib import Path
sys.path.insert(0, r'E:/Develop/WorkBuddy/2026-12-05-23-54-00/qol/work')
import copy_slot2_133 as c

A = Path(r'C:/Users/Yuruiew/AppData/Roaming/Nippon Ichi Software, Inc/Honogurashinoniwa/76561198343164886')
BAK = Path(r'E:/Develop/WorkBuddy/2026-12-05-23-54-00/qol/backup_saves')
BLOCK = 416
def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()

ts = time.strftime('%Y%m%d_%H%M%S')
bak = BAK / f'{ts}_remove_autosave8'
bak.mkdir(parents=True)
for f in ('save.lst', 'save.008', '.systemsave'):
    if (A / f).exists(): shutil.copy2(A / f, bak / f)
print('backup ->', bak)

lst = (A / 'save.lst').read_bytes()
usize = struct.unpack_from('<I', lst, 16)[0]
raw = c.decode_ver4(lst, usize)
n = struct.unpack_from('<I', raw, 0)[0]
assert n == 7 and len(raw) == 4 + BLOCK * 7
ids = [struct.unpack_from('<I', raw, 4 + BLOCK * i)[0] for i in range(n)]
assert ids == [1, 2, 3, 4, 5, 7, 8], ids
new_raw = bytearray(raw[:4 + BLOCK * 6])
struct.pack_into('<I', new_raw, 0, 6)
new_lst = c.build_container(bytes(new_raw))
assert c.decode_ver4(new_lst, len(new_raw)) == bytes(new_raw)
(A / 'save.lst.tmp').write_bytes(new_lst)
os.replace(A / 'save.lst.tmp', A / 'save.lst')
os.remove(A / 'save.008')
print('save.lst rewritten:', len(new_lst), 'bytes sha', sha(A / 'save.lst')[:16], '; save.008 removed')
# re-add OffMode tail? 之前 6 块版本 (2509B) 末尾带 OffMode\\0\\0，这里检查是否需要
