# -*- coding: utf-8 -*-
"""
查 RVA 的直接调用点（E8 rel32 / E9 rel32 字节级扫描）。
用法: python qol/work/find_callers.py 0x13EDB0 0x2AB660 0x15CD40
"""
import struct
import sys

EXE = r'D:/Game/Steam/steamapps/common/Village in the Shade/village.exe'
IMAGE_BASE = 0x140000000


def sections(d):
    pe = struct.unpack_from('<I', d, 0x3c)[0]
    nsec = struct.unpack_from('<H', d, pe + 6)[0]
    opt = pe + 24
    magic = struct.unpack_from('<H', d, opt)[0]
    dd = opt + (112 if magic == 0x20b else 96)
    so = opt + struct.unpack_from('<H', d, pe + 20)[0]
    secs = []
    for i in range(nsec):
        o = so + i * 40
        name = d[o:o + 8].rstrip(b'\x00').decode('latin1')
        vsz, va, rsz, ra = struct.unpack_from('<IIII', d, o + 8)
        secs.append((name, va, vsz, ra, rsz))
    return secs, pe, dd


def main():
    targets = [int(a, 16) for a in sys.argv[1:]] or [0x13EDB0]
    d = open(EXE, 'rb').read()
    secs, pe, dd = sections(d)
    print('exe size', len(d), 'sections:', [s[0] for s in secs])

    for tgt in targets:
        print(f'\n=== 目标 RVA 0x{tgt:X} ===')
        # 目标在哪个段
        for name, va, vsz, ra, rsz in secs:
            if va <= tgt < va + max(vsz, rsz):
                print(f'  位于段 {name}  RVA 0x{tgt:X}')
                break
        hits = []
        for name, va, vsz, ra, rsz in secs:
            if not (rsz and name in ('.text', '.textbss', 'CODE')):
                # 代码段才可能含 call
                pass
            data = d[ra:ra + rsz] if rsz else b''
            n = len(data)
            for i in range(n - 5):
                op = data[i]
                if op not in (0xE8, 0xE9):
                    continue
                rel = struct.unpack_from('<i', data, i + 1)[0]
                src_rva = va + i
                dst = src_rva + 5 + rel
                if dst == tgt:
                    hits.append((name, src_rva, op))
        print(f'  命中 {len(hits)} 处')
        for name, src, op in hits[:20]:
            kind = 'call' if op == 0xE8 else 'jmp '
            print(f'    {kind} @ RVA 0x{src:X}  (VA 0x{IMAGE_BASE + src:X})  [{name}]')


if __name__ == '__main__':
    main()
