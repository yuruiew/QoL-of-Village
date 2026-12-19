# -*- coding: utf-8 -*-
"""
通过 RTTI 链定位 vtable:
  TypeDescriptor 名 (".?AVClassName@@") -> TD 起点 = 名串 RVA - 0x10
  -> 在 .rdata 扫 COL: u32(0)==1 且 u32(0xC)==TD_RVA
  -> 在 .rdata 找对 COL 的绝对指针(imagebase+COL) -> 该位置 +8 即 vtable

用法: python qol/work/rtti_find.py CLivestockStatus CCreatureStatus ...
"""
import struct
import sys

EXE = r'D:/Game/Steam/steamapps/common/Village in the Shade/village.exe'
IMAGE_BASE = 0x140000000


def load():
    d = open(EXE, 'rb').read()
    pe = struct.unpack_from('<I', d, 0x3c)[0]
    nsec = struct.unpack_from('<H', d, pe + 6)[0]
    opt = pe + 24
    imgbase = struct.unpack_from('<Q', d, opt + 24)[0]
    so = opt + struct.unpack_from('<H', d, pe + 20)[0]
    secs = []
    for i in range(nsec):
        o = so + i * 40
        nm = d[o:o + 8].rstrip(b'\0').decode()
        vsz, va, rsz, ra = struct.unpack_from('<IIII', d, o + 8)
        secs.append((nm, va, vsz, ra, rsz))
    return d, secs, imgbase


def off2rva(secs, off):
    for nm, va, vsz, ra, rsz in secs:
        if ra <= off < ra + rsz:
            return va + (off - ra)
    return None


def rva2off(secs, rva):
    for nm, va, vsz, ra, rsz in secs:
        if va <= rva < va + max(vsz, rsz):
            return ra + (rva - va)
    return None


def find_vtable_for(d, secs, imgbase, cls):
    name = ('.?AV' + cls + '@@').encode()
    off = d.find(name)
    if off < 0:
        # 也可能是 .?AU 结构体
        name = ('.?AU' + cls + '@@').encode()
        off = d.find(name)
    if off < 0:
        return None
    td_rva = off2rva(secs, off) - 0x10

    # 找 COL
    cols = []
    for nm, va, vsz, ra, rsz in secs:
        if nm not in ('.rdata', '.data'):
            continue
        blob = d[ra:ra + rsz]
        pos = 0
        while True:
            j = blob.find(struct.pack('<I', td_rva), pos)
            if j < 0:
                break
            pos = j + 1
            # +0xC == td_rva, 检查 +0 是 1
            if j - 0xC >= 0 and struct.unpack_from('<I', blob, j - 0xC)[0] == 1:
                cols.append(va + j - 0xC)

    results = []
    for col in cols:
        target = struct.pack('<Q', imgbase + col)
        # 在整个文件找这个 qword（通常在 .rdata）
        pos = 0
        while True:
            j = d.find(target, pos)
            if j < 0:
                break
            pos = j + 1
            r = off2rva(secs, j)
            if r is None:
                continue
            # vtable 在指针后 8 字节开始
            results.append((r + 8, col))
    return td_rva, cols, results


def main():
    d, secs, imgbase = load()
    names = sys.argv[1:]
    if not names:
        names = ['CLivestockStatus', 'CCreatureStatus', 'CCom_Unit_Livestock']
    for cls in names:
        try:
            res = find_vtable_for(d, secs, imgbase, cls)
        except Exception as e:
            print(cls, 'ERR', e)
            continue
        if not res:
            print(f'{cls}: NOT FOUND')
            continue
        td, cols, vts = res
        print(f'{cls}: TD=0x{td:X} COL={[hex(c) for c in cols]} vtables={[hex(v) for v,_ in vts]}')


if __name__ == '__main__':
    main()
