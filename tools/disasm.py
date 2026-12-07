# -*- coding: utf-8 -*-
"""
反汇编指定 RVA 区间（village.exe，ImageBase 0x140000000）。
用法: python qol/work/disasm.py 0x4C7400 0x4C7620 [--bytes 0x13EDB0:64]
"""
import struct
import sys

from capstone import Cs, CS_ARCH_X86, CS_MODE_64

EXE = r'D:/Game/Steam/steamapps/common/Village in the Shade/village.exe'
IMAGE_BASE = 0x140000000


def load():
    d = open(EXE, 'rb').read()
    pe = struct.unpack_from('<I', d, 0x3c)[0]
    nsec = struct.unpack_from('<H', d, pe + 6)[0]
    opt = pe + 24
    so = opt + struct.unpack_from('<H', d, pe + 20)[0]
    secs = []
    for i in range(nsec):
        o = so + i * 40
        name = d[o:o + 8].rstrip(b'\x00').decode('latin1')
        vsz, va, rsz, ra = struct.unpack_from('<IIII', d, o + 8)
        secs.append((name, va, vsz, ra, rsz))
    return d, secs


def rva2off(secs, rva):
    for name, va, vsz, ra, rsz in secs:
        if va <= rva < va + max(vsz, rsz):
            return ra + (rva - va), rsz - (rva - va)
    return None, 0


def main():
    d, secs = load()
    md = Cs(CS_ARCH_X86, CS_MODE_64)
    md.detail = True

    args = sys.argv[1:]
    bmode = None
    for a in args:
        if a.startswith('--bytes'):
            bmode = a.split('=', 1)[1] if '=' in a else None
    if '--bytes' in args:
        i = args.index('--bytes')
        spec = args[i + 1]
        start, ln = spec.split(':')
        rva, n = int(start, 16), int(ln)
        off, avail = rva2off(secs, rva)
        code = d[off:off + n]
        print(f'--- raw bytes @ RVA 0x{rva:X} ---')
        print(code.hex(' '))
        for ins in md.disasm(code, IMAGE_BASE + rva):
            print(f'  0x{ins.address - IMAGE_BASE:08X}  {ins.mnemonic:<8} {ins.op_str}')
        return

    if len(args) < 2:
        print(__doc__)
        return
    start = int(args[0], 16)
    end = int(args[1], 16)
    off, avail = rva2off(secs, start)
    code = d[off:off + min(end - start, avail)]
    print(f'--- disasm RVA 0x{start:X}..0x{end:X} ({len(code)} bytes) ---')
    for ins in md.disasm(code, IMAGE_BASE + start):
        mark = ''
        if ins.mnemonic in ('call', 'jmp'):
            op = ins.op_str
            if op.startswith('0x'):
                tgt = int(op, 16) - IMAGE_BASE
                mark = f'   ; -> RVA 0x{tgt:X}'
        print(f'0x{ins.address - IMAGE_BASE:08X}  {ins.bytes.hex():<20} {ins.mnemonic:<8} {ins.op_str}{mark}')


if __name__ == '__main__':
    main()
