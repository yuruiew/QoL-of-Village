#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
MonsterMark 自检门禁模拟器
--------------------------
把 night_map_markers.inl 里 InstallNightMapMarkers() 的 semanticsOk 逐条在
新版 exe 镜像上求值，定位"哪一条不成立"。

用法:
  python work/mm_gate.py            # 全量判定
  python work/mm_gate.py --json     # 机器可读
"""
import os, re, sys, json, struct

EXE = r'D:/Game/Steam/steamapps/common/Village in the Shade/village.exe'
INL = r'E:/Develop/WorkBuddy/2026-12-05-23-54-00/qol/build/src/MonsterMark/night_map_markers.inl'


# ---------------------------------------------------------------- PE 镜像
def load_image(path):
    import pefile
    pe = pefile.PE(path, fast_load=True)
    raw = open(path, 'rb').read()
    secs = [(s.Name.rstrip(b'\0').decode(errors='replace'), s.VirtualAddress,
             s.PointerToRawData, s.Misc_VirtualSize, s.SizeOfRawData) for s in pe.sections]
    size = max(va + max(vs, rs) for n, va, po, vs, rs in secs)
    img = bytearray(size)
    for n, va, po, vs, rs in secs:
        img[va:va + rs] = raw[po:po + rs]
    return img, pe.OPTIONAL_HEADER.ImageBase


class Image:
    def __init__(self, path):
        self.img, self.ib = load_image(path)
        self.rva_of = {}

    def rd(self, rva, n):
        if rva < 0 or rva + n > len(self.img):
            return b''
        return bytes(self.img[rva:rva + n])

    def u32(self, rva):
        b = self.rd(rva, 4)
        return struct.unpack('<I', b)[0] if len(b) == 4 else None

    def u64(self, rva):
        b = self.rd(rva, 8)
        return struct.unpack('<Q', b)[0] if len(b) == 8 else None

    def cstr(self, rva, limit=256):
        b = self.rd(rva, limit)
        e = b.find(b'\0')
        return b[:e] if e >= 0 else b


# ---------------------------------------------------------------- 源码解析
def strip_comments(s):
    s = re.sub(r'/\*.*?\*/', ' ', s, flags=re.S)
    out = []
    for line in s.split('\n'):
        i = line.find('//')
        out.append(line[:i] if i >= 0 else line)
    return '\n'.join(out)


ARR_RE = re.compile(r'unsigned\s+char\s+(\w+)\s*\[[^\]]*\]\s*=\s*\{(.*?)\}\s*;', re.S)


def parse_arrays(src):
    out = {}
    for m in ARR_RE.finditer(src):
        name, body = m.group(1), m.group(2)
        bs, ok = [], True
        for tok in body.split(','):
            tok = tok.strip()
            if not tok:
                continue
            try:
                bs.append(int(tok, 0) & 0xff)
            except ValueError:
                ok = False
                break
        if ok and bs:
            out[name] = bytes(bs)
    return out


def parse_rvas(src):
    out = {}
    for m in re.finditer(r'\b(RVA_[A-Z0-9_]+)\s*=\s*(0x[0-9A-Fa-f]+)\s*;', src):
        out.setdefault(m.group(1), int(m.group(2), 16))
    return out


def parse_memcmps(src, arrays, rvas):
    """返回 (目标RVA, 数组名, 长度) 列表；支持 base + RVA_X 与 base + 0xLITERAL"""
    out = []
    pat = re.compile(
        r'memcmp\s*\(\s*(?:reinterpret_cast<[^>]*>\s*\(\s*)?'
        r'(?:[A-Za-z_][\w]*\s*\+\s*)?'          # spatialEntry 之类
        r'(?:base\s*\+\s*)?(RVA_[A-Z0-9_]+|0x[0-9A-Fa-f]+)'
        r'(?:\s*\+\s*(0x[0-9A-Fa-f]+))?'
        r'\s*\)?\s*,\s*(\w+)\s*,\s*(sizeof\s*\(\s*\w+\s*\)|0x[0-9A-Fa-f]+|\d+)\s*\)')
    for m in pat.finditer(src):
        key, extra, arr, ln = m.group(1), m.group(2), m.group(3), m.group(4)
        if arr not in arrays:
            continue
        rva = rvas.get(key) if key.startswith('RVA_') else int(key, 16)
        if rva is None:
            continue
        if extra:
            rva += int(extra, 16)
        if ln.startswith('sizeof'):
            n = len(arrays[arr])
        else:
            n = int(ln, 0)
        out.append(dict(rva=rva, rva_name=key, extra=int(extra, 16) if extra else 0,
                        array=arr, length=n))
    # 去重
    seen, uniq = set(), []
    for r in out:
        k = (r['rva'], r['array'])
        if k in seen:
            continue
        seen.add(k)
        uniq.append(r)
    return uniq


# ---------------------------------------------------------------- 求值
def main():
    src_raw = open(INL, encoding='utf-8', errors='replace').read()
    src = strip_comments(src_raw)
    arrays = parse_arrays(src)
    rvas = parse_rvas(src)
    mems = parse_memcmps(src, arrays, rvas)

    im = Image(EXE)
    rows = []
    for r in mems:
        want = arrays[r['array']][:r['length']]
        got = im.rd(r['rva'], len(want))
        ok = got == want
        rows.append(dict(kind='memcmp', name=f"{r['rva_name']}+{r['extra']:#x}" if r['extra'] else r['rva_name'],
                         rva=r['rva'], array=r['array'], n=len(want), ok=ok,
                         got=got.hex(), want=want.hex()))
    print(f'数组 {len(arrays)}  常量 {len(rvas)}  memcmp 检查 {len(mems)}')
    print(f'\n{"结果":<6}{"常量":<40}{"RVA":>10}{"字节":>6}  说明')
    print('-' * 100)
    bad = 0
    for r in rows:
        if not r['ok']:
            bad += 1
            # 统计差异位置
            g, w = bytes.fromhex(r['got']), bytes.fromhex(r['want'])
            diff = sum(1 for a, b in zip(g, w) if a != b)
            note = f'{diff}/{r["n"]} 字节不同'
        else:
            note = 'match'
        print(f'{"OK" if r["ok"] else "FAIL":<6}{r["name"]:<40}{r["rva"]:#10x}{r["n"]:>6}  {note}')
    print(f'\nmemcmp: {len(rows)-bad}/{len(rows)} 通过')
    if '--json' in sys.argv:
        json.dump(dict(rows=rows, rvas=rvas), open('work/mm_gate.json', 'w'), indent=1)


if __name__ == '__main__':
    main()
