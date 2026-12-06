#!/usr/bin/env python3
# -*- coding: utf-8 -*-
import struct
import pefile

EXE = r'D:/Game/Steam/steamapps/common/Village in the Shade/village.exe'


class PE:
    def __init__(self, path):
        self.pe = pefile.PE(path, fast_load=True)
        self.raw = open(path, 'rb').read()
        self.ib = self.pe.OPTIONAL_HEADER.ImageBase
        self.secs = [(s.Name.rstrip(b'\0').decode(errors='replace'), s.VirtualAddress,
                      s.PointerToRawData, s.Misc_VirtualSize, s.SizeOfRawData)
                     for s in self.pe.sections]

    def rva2off(self, rva):
        for n, va, po, vs, rs in self.secs:
            if va <= rva < va + max(vs, rs):
                d = rva - va
                if d < rs:
                    return po + d
        return None

    def off2rva(self, off):
        for n, va, po, vs, rs in self.secs:
            if po <= off < po + rs:
                return va + (off - po)
        return None

    def rd(self, rva, n):
        o = self.rva2off(rva)
        if o is None or o + n > len(self.raw):
            return b''
        return self.raw[o:o + n]

    def u32(self, rva):
        b = self.rd(rva, 4)
        return struct.unpack('<I', b)[0] if len(b) == 4 else None

    def u64(self, rva):
        b = self.rd(rva, 8)
        return struct.unpack('<Q', b)[0] if len(b) == 8 else None

    def cstr(self, rva):
        o = self.rva2off(rva)
        if o is None:
            return ''
        e = self.raw.find(b'\0', o)
        return self.raw[o:e].decode('latin1')

    def find_all(self, pat, limit=2000):
        out, i = [], 0
        while len(out) < limit:
            j = self.raw.find(pat, i)
            if j < 0:
                break
            r = self.off2rva(j)
            if r is not None:
                out.append(r)
            i = j + 1
        return out


pe = PE(EXE)
TYPES = {
    'CTask_MainMenu_Map': (0x10b8c18, 0x10B4690),
    'CMapStampStatus': (0x1094050, 0x108FED0),
    'CCreatureStatus': (0x10903f0, 0x108C270),
    'CMapInformation': (0x10a36c0, 0x109F520),
    'CCom_Map': (0x109f490, 0x109A7E8),
    'CPlayerStatus': (0x1095ef0, 0x1091888),
}

for nm, (name_rva, old_name_rva) in TYPES.items():
    ptd = name_rva - 0x10          # TypeDescriptor 结构起点（name 在 +0x10）
    old_ptd = old_name_rva - 0x10
    pat = struct.pack('<I', ptd)
    cands = []
    for h in pe.find_all(pat):
        # h 是 pTypeDescriptor 字段的 RVA -> COL = h - 0xC
        col = h - 0xC
        sig, off, cd, p, pcd, pself = struct.unpack('<IIIIII', pe.rd(col, 24))
        if sig not in (0, 1) or off != 0:
            continue
        if p != ptd:
            continue
        cands.append((col, sig, pcd, pself))
    print(f'\n{nm}: typeDesc={ptd:#x} (old {old_ptd:#x}, d={ptd-old_ptd:+#x})')
    for col, sig, pcd, pself in cands:
        print(f'   COL={col:#x} sig={sig} classDesc={pcd:#x} self={pself:#x}')
        pat2 = struct.pack('<Q', pe.ib + col)
        for h in pe.find_all(pat2):
            vt = h + 8
            slots = [pe.u64(vt + 8 * i) for i in range(6)]
            print('      vtable', hex(vt), [hex(s - pe.ib) if s else None for s in slots])
