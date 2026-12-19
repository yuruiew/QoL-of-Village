# -*- coding: utf-8 -*-
"""把「第一/最新的正常存档」(边缘 092:06:04) 复制覆盖到「还没有名字」的槽位（id 7）

做法：
 1) 备份 save.007 / save.lst 到 qol/backup_saves/<ts>_pre_overwrite/
 2) save.007 <- save.003 的完整字节（mtime 对齐）
 3) save.lst 的第 6 个槽位块(id=7) 整块替换为 id=3 的块（仅首 4 字节槽位号改为 7）
"""
import struct, sys, shutil, time, os, hashlib
from pathlib import Path
sys.path.insert(0, r'E:/Develop/WorkBuddy/2026-12-05-23-54-00/qol/work')
import copy_slot2_133 as c

A = Path(r'C:/Users/Yuruiew/AppData/Roaming/Nippon Ichi Software, Inc/Honogurashinoniwa/76561198343164886')
SRC_ID = 3
DST_ID = 7
BLOCK = 416

def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()

ts = time.strftime('%Y%m%d_%H%M%S')
bak = Path(r'E:/Develop/WorkBuddy/2026-12-05-23-54-00/qol/backup_saves') / f'{ts}_pre_overwrite'
bak.mkdir(parents=True)
for f in ('save.007', 'save.lst', '.systemsave'):
    shutil.copy2(A / f, bak / f)
print('backup ->', bak)

# --- 1) 覆盖 save.007 ---
src = A / f'save.{SRC_ID:03d}'
dst = A / f'save.{DST_ID:03d}'
tmp = A / 'save.007.tmp'
shutil.copyfile(src, tmp)
os.replace(tmp, dst)
st = src.stat()
os.utime(dst, (st.st_atime, st.st_mtime))
print('save.007 <- save.003 ok, sha', sha(dst)[:16])

# --- 2) 改写 save.lst ---
lst = (A / 'save.lst').read_bytes()
usize = struct.unpack_from('<I', lst, 16)[0]
raw = bytearray(c.decode_ver4(lst, usize))
n = struct.unpack_from('<I', raw, 0)[0]
assert n == 6 and struct.unpack_from('<I', raw, 4 + BLOCK*5)[0] == DST_ID
b_src = bytes(raw[4 + BLOCK*(SRC_ID-1): 4 + BLOCK*SRC_ID])
b_dst = bytearray(b_src)
struct.pack_into('<I', b_dst, 0, DST_ID)
raw[4 + BLOCK*5: 4 + BLOCK*6] = b_dst
new_lst = c.build_container(bytes(raw))
# 校验
chk = c.decode_ver4(new_lst, usize)
assert chk == bytes(raw)
(A / 'save.lst.tmp').write_bytes(new_lst)
os.replace(A / 'save.lst.tmp', A / 'save.lst')
os.utime(A / 'save.lst', (st.st_atime, st.st_mtime))
print('save.lst', len(new_lst), 'bytes, sha', sha(A / 'save.lst')[:16], 'mtime set')

# --- 3) 写后核对 ---
raw2 = c.decode_ver4((A / 'save.lst').read_bytes(), usize)
for i in range(6):
    b = raw2[4 + BLOCK*i: 4 + BLOCK*(i+1)]
    print(' slot block', i, 'id', struct.unpack_from('<I', b, 0)[0], 'len-hdr', struct.unpack_from('<I', b, 0x31)[0])
print('slot7 block == slot3 block (except id):', raw2[4+BLOCK*5:4+BLOCK*6][4:] == b_src[4:])
print('save.007 == save.003:', sha(dst) == sha(src))
