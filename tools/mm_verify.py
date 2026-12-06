#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""在 Python 里复刻 InstallNightMapMarkers 的 semanticsOk 判定，编译前先跑一遍。"""
import os, re, struct, sys
import pefile

SRC = r'E:/Develop/WorkBuddy/2026-12-05-23-54-00/qol/build/src/MonsterMark'
EXE = r'D:/Game/Steam/steamapps/common/Village in the Shade/village.exe'

pe = pefile.PE(EXE, fast_load=True)
RAW = open(EXE, 'rb').read()
IB = pe.OPTIONAL_HEADER.ImageBase
SECS = [(s.VirtualAddress, s.PointerToRawData, s.Misc_VirtualSize, s.SizeOfRawData)
        for s in pe.sections]


def r2o(r):
    for va, po, vs, rs in SECS:
        if va <= r < va + max(vs, rs):
            d = r - va
            if d < rs:
                return po + d
    return None


def rd(r, n):
    o = r2o(r)
    return RAW[o:o + n] if o is not None else b''


def u32(r):
    b = rd(r, 4)
    return struct.unpack('<I', b)[0] if len(b) == 4 else None


def u64(r):
    b = rd(r, 8)
    return struct.unpack('<Q', b)[0] if len(b) == 8 else None


txt = ''
for f in os.listdir(SRC):
    if f.endswith(('.cpp', '.inl', '.h')) and not f.startswith('_bak'):
        txt += '\n' + open(os.path.join(SRC, f), encoding='utf-8', errors='replace').read()
txt = re.sub(r'/\*.*?\*/', ' ', txt, flags=re.S)
txt = '\n'.join(l[:l.find('//')] if l.find('//') >= 0 else l for l in txt.split('\n'))

RVA = {}
for m in re.finditer(r'\b(RVA_[A-Z0-9_]+)\s*=\s*(0x[0-9A-Fa-f]+)\s*;', txt):
    RVA.setdefault(m.group(1), int(m.group(2), 16))

ARR = {}
for m in re.finditer(r'unsigned\s+char\s+(\w+)\s*\[[^\]]*\]\s*=\s*\{(.*?)\}\s*;', txt, re.S):
    bs, ok = [], True
    for t in m.group(2).split(','):
        t = t.strip()
        if not t:
            continue
        try:
            bs.append(int(t, 0))
        except ValueError:
            ok = False
    if ok and bs:
        ARR[m.group(1)] = bytes(bs)

fails = []
oks = 0


def check(cond, label):
    global oks
    if cond:
        oks += 1
    else:
        fails.append(label)


# 1) memcmp(base + RVA [+off], array, sizeof(array))
n_memcmp = 0
for m in re.finditer(r'memcmp\s*\(\s*(?:reinterpret_cast<[^>]*>\s*\(\s*)?[^,()]*?\(\s*[^,]*?\+\s*'
                     r'(RVA_[A-Z0-9_]+)\s*(\+\s*(0x[0-9A-Fa-f]+))?\s*\)\s*,\s*(\w+)\s*,', txt):
    name, off, arr = m.group(1), m.group(2), m.group(4)
    if name not in RVA or arr not in ARR or arr in ('hook', 'rangeHook'):
        continue
    o = int(off.replace('+', '').strip(), 16) if off else 0
    addr = RVA[name] + o
    n_memcmp += 1
    check(rd(addr, len(ARR[arr])) == ARR[arr], f'memcmp {name}+{o:#x} [{arr}] @{addr:#x}')

# 2) spatialEntry
check(rd(RVA['RVA_NIGHT_SPATIAL_SEARCH'], len(ARR['spatialExpected'])) == ARR['spatialExpected'],
      'memcmp spatialEntry')
n_memcmp += 1

# 3) 直接调用目标
n_call = 0
for m in re.finditer(r'CodeDirectCallTargets\(\s*base\s*\+\s*(RVA_\w+)\s*,\s*base\s*\+\s*(RVA_\w+)\s*\)', txt):
    a, b = m.group(1), m.group(2)
    if a not in RVA or b not in RVA:
        fails.append(f'CodeDirectCallTargets 缺常量 {a}/{b}')
        continue
    site = RVA[a]
    o = r2o(site)
    n_call += 1
    if o is None or RAW[o] != 0xE8:
        check(False, f'call {a}->{b}: 非 E8 @{site:#x}')
        continue
    tgt = site + 5 + struct.unpack('<i', RAW[o + 1:o + 5])[0]
    check(tgt == RVA[b], f'call {a}->{b}: 实际 {tgt:#x} 期望 {RVA[b]:#x}')

# 4) RTTI / vtable
n_type = 0
for m in re.finditer(r'NightCheckType\(\s*base\s*,\s*(RVA_\w+)\s*,\s*(RVA_\w+)\s*,\s*(RVA_\w+)\s*,\s*"([^"]+)"\s*\)', txt):
    vt, col, ty, nm = m.group(1), m.group(2), m.group(3), m.group(4)
    n_type += 1
    if not all(k in RVA for k in (vt, col, ty)):
        fails.append(f'NightCheckType 缺常量 {vt}/{col}/{ty}')
        continue
    back = u64(RVA[vt] - 8)
    check(back is not None and back - IB == RVA[col],
          f'{nm} vtable[-8]={hex(back-IB) if back else None} 期望 {RVA[col]:#x}')
    name = rd(RVA[ty] + 16, len(nm) + 1)
    check(name == nm.encode('latin1') + b'\0', f'{nm} type name @{RVA[ty]+16:#x} = {name!r}')

# 5) 回调 vtable COL
back = u64(RVA['RVA_NIGHT_CREATURE_CALLBACK_VTABLE'] - 8)
check(back - IB == RVA['RVA_NIGHT_CREATURE_CALLBACK_COL'], 'callback vtable[-8] == COL')

# 6) vtable 槽位
def slot(rva, i):
    v = u64(RVA[rva] + 8 * i)
    return v - IB if v else None


for vt, i, tgt, lab in (
        ('RVA_NIGHT_MAP_TASK_VTABLE', 29, 'RVA_NIGHT_MAP_TASK_INITIALIZE', 'mapTask[29]'),
        ('RVA_NIGHT_MAP_STAMP_VTABLE', 0, 'RVA_NIGHT_MAP_STAMP_DESTROY', 'stamp[0]'),
        ('RVA_NIGHT_CREATURE_VTABLE', 0, 'RVA_NIGHT_CREATURE_DESTROY', 'creature[0]'),
        ('RVA_NIGHT_CREATURE_CALLBACK_VTABLE', 0, 'RVA_NIGHT_CREATURE_CALLBACK_COPY', 'cb[0]'),
        ('RVA_NIGHT_CREATURE_CALLBACK_VTABLE', 2, 'RVA_NIGHT_CREATURE_CALLBACK_INVOKE', 'cb[2]'),
        ('RVA_NIGHT_CREATURE_CALLBACK_VTABLE', 4, 'RVA_NIGHT_CREATURE_CALLBACK_DESTROY', 'cb[4]')):
    check(slot(vt, i) == RVA[tgt], f'{lab} = {hex(slot(vt,i) or 0)} 期望 {RVA[tgt]:#x}')

# 7) 字符串
check(rd(RVA['RVA_NIGHT_CREATURE_ID_FORMAT'], 14) == b'pop_sensor_%s\0',
      f'pop_sensor 字符串 @{RVA["RVA_NIGHT_CREATURE_ID_FORMAT"]:#x}')

# 8) 锚点搜索函数二次校验
check(rd(RVA['RVA_NIGHT_EXACT_ANCHOR_SEARCH'], 14) == ARR['anchorExpected'], 'anchor prologue')
check(rd(RVA['RVA_NIGHT_EXACT_ANCHOR_SEARCH'] + 13, 7) == ARR['subRspExpected'], 'anchor sub-rsp')
# 9) 挂点页保护用的原始字节
check(rd(RVA['RVA_NIGHT_MAP_VECTOR_RANGE_LOAD'], 14) == ARR['vectorRangeOriginal'], 'range hook 原始字节')
check(rd(RVA['RVA_NIGHT_MAP_REDRAW'], 18) == ARR['redrawExpected'], 'redraw hook 原始字节')
# 10) offsetLoad 硬编码
check(rd(0x2F81E2, 22) == ARR['offsetLoadExpected'], 'offsetLoad @0x2F81E2')

print(f'memcmp 项 {n_memcmp} | 调用目标 {n_call} | RTTI {n_type}')
print(f'通过 {oks}  失败 {len(fails)}')
for f in fails:
    print('  FAIL', f)
sys.exit(1 if fails else 0)
