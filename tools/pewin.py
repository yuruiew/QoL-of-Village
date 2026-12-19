# -*- coding: utf-8 -*-
"""新 exe 通用读取/扫描辅助（v1.33 适配用）"""
import struct

EXE = r'D:/Game/Steam/steamapps/common/Village in the Shade/village.exe'
IMAGE_BASE = 0x140000000


class PE:
    def __init__(self, path=EXE):
        self.path = path
        self.raw = open(path, 'rb').read()
        pe = struct.unpack_from('<I', self.raw, 0x3c)[0]
        nsec = struct.unpack_from('<H', self.raw, pe + 6)[0]
        opt = pe + 24
        self.entry = struct.unpack_from('<I', self.raw, opt + 16)[0]
        self.base = struct.unpack_from('<Q', self.raw, opt + 24)[0]
        so = opt + struct.unpack_from('<H', self.raw, pe + 20)[0]
        self.secs = []
        for i in range(nsec):
            o = so + i * 40
            nm = self.raw[o:o + 8].rstrip(b'\0').decode(errors='replace')
            vsz, va, rsz, ra = struct.unpack_from('<IIII', self.raw, o + 8)
            self.secs.append((nm, va, vsz, ra, rsz))
        self.text = self.section('.text')

    def section(self, name):
        for nm, va, vsz, ra, rsz in self.secs:
            if nm == name:
                return va, vsz, ra, rsz
        return None

    def r2o(self, rva):
        for nm, va, vsz, ra, rsz in self.secs:
            if va <= rva < va + max(vsz, rsz):
                d = rva - va
                if d < rsz:
                    return ra + d
        return None

    def o2r(self, off):
        for nm, va, vsz, ra, rsz in self.secs:
            if ra <= off < ra + rsz:
                return va + (off - ra)
        return None

    def rd(self, rva, n):
        o = self.r2o(rva)
        if o is None:
            return b''
        return self.raw[o:o + n]

    def u32(self, rva):
        b = self.rd(rva, 4)
        return struct.unpack('<I', b)[0] if len(b) == 4 else None

    def u64(self, rva):
        b = self.rd(rva, 8)
        return struct.unpack('<Q', b)[0] if len(b) == 8 else None

    def i32(self, rva):
        b = self.rd(rva, 4)
        return struct.unpack('<i', b)[0] if len(b) == 4 else None

    def text_bytes(self):
        va, vsz, ra, rsz = self.text
        return va, self.raw[ra:ra + rsz]

    def find_pat(self, pattern, limit=50):
        """pattern: bytes，支持 '??' 通配（用 None 表示）。返回 RVA 列表（.text 内）"""
        if isinstance(pattern, str):
            toks = pattern.split()
            pat = [None if t in ('??', '?') else int(t, 16) for t in toks]
        else:
            pat = list(pattern)
        va, blob = self.text_bytes()
        n = len(pat)
        anchor_idx = next((i for i, x in enumerate(pat) if x is not None), 0)
        anchor = pat[anchor_idx]
        out = []
        i = 0
        while len(out) < limit:
            j = blob.find(bytes([anchor]), i)
            if j < 0:
                break
            i = j + 1
            start = j - anchor_idx
            if start < 0 or start + n > len(blob):
                continue
            ok = True
            for k in range(n):
                if pat[k] is not None and blob[start + k] != pat[k]:
                    ok = False
                    break
            if ok:
                out.append(va + start)
        return out

    def find_all_rva(self, needle, limit=50):
        """在全文件按字节串查找，返回所有 RVA"""
        out = []
        i = 0
        while len(out) < limit:
            j = self.raw.find(needle, i)
            if j < 0:
                break
            i = j + 1
            r = self.o2r(j)
            if r is not None:
                out.append(r)
        return out

    def lea_refs(self, target_rva, limit=30):
        """字节级扫 .text 里 RIP 相对 lea 引用 target_rva 的指令 RVA"""
        va, blob = self.text_bytes()
        out = []
        for i in range(0, len(blob) - 7):
            if blob[i] not in (0x48, 0x4C):
                continue
            if blob[i + 1] != 0x8D:
                continue
            if (blob[i + 2] & 0xC7) != 0x05:
                continue
            disp = struct.unpack_from('<i', blob, i + 3)[0]
            if va + i + 7 + disp == target_rva:
                out.append(va + i)
                if len(out) >= limit:
                    break
        return out


if __name__ == '__main__':
    p = PE()
    print('sections:')
    for s in p.secs:
        print(' ', s)
