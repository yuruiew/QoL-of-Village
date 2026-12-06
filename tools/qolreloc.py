#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
QoL mod 常量重定位工具
----------------------
输入: 源码目录 (v1.30 / build 25640656 的常量) + 新版 exe (v1.32 / build 26775982)
输出: 每个代码地址的新值 + 证据 (唯一字节命中 / 簇偏移外推 / 语义校验)

用法:
  python work/qolreloc.py <mod目录> [--json out.json]
"""
import os, re, sys, json, struct
import pefile

NEW_EXE = r'D:/Game/Steam/steamapps/common/Village in the Shade/village.exe'
OLD_EXE = r'D:/Game/Village in the Shade/village.exe'          # 24771274 (v1.06)
TEXT_LO, TEXT_HI = 0x1000, 0xA30000


class PE:
    def __init__(self, path):
        self.path = path
        self.pe = pefile.PE(path, fast_load=True)
        self.raw = open(path, 'rb').read()
        self.ib = self.pe.OPTIONAL_HEADER.ImageBase
        self.secs = [(s.Name.rstrip(b'\0').decode(errors='replace'),
                      s.VirtualAddress, s.PointerToRawData,
                      s.Misc_VirtualSize, s.SizeOfRawData) for s in self.pe.sections]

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
        return self.raw[o:o + n] if o is not None else b''

    def u32(self, rva):
        b = self.rd(rva, 4)
        return struct.unpack('<I', b)[0] if len(b) == 4 else None

    def u64(self, rva):
        b = self.rd(rva, 8)
        return struct.unpack('<Q', b)[0] if len(b) == 8 else None

    def find_all(self, pat, limit=64):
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


# ---------- 源码解析 ----------

def strip_comments(s):
    """移除 // 与 /* */ 注释，保留字符串"""
    s = re.sub(r'/\*.*?\*/', ' ', s, flags=re.S)
    out = []
    for line in s.split('\n'):
        # 简单处理：忽略行内 // （避免误伤 http:// 之类，这里源码无此情况）
        idx = line.find('//')
        if idx >= 0:
            line = line[:idx]
        out.append(line)
    return '\n'.join(out)


ARR_RE = re.compile(
    r'(?:static\s+)?(?:const\s+)?unsigned\s+char\s+(\w+)\s*\[\s*\w*\s*\]\s*=\s*\{(.*?)\}\s*;',
    re.S)


def parse_arrays(src):
    arrs = {}
    for m in ARR_RE.finditer(src):
        name, body = m.group(1), m.group(2)
        bs = []
        ok = True
        for tok in body.split(','):
            tok = tok.strip()
            if not tok:
                continue
            if tok.lower().startswith('0x'):
                try:
                    bs.append(int(tok, 16))
                except ValueError:
                    ok = False
            elif tok.isdigit():
                bs.append(int(tok))
            else:
                ok = False
        if ok and bs:
            arrs[name] = bytes(bs)
    return arrs


def parse_rva_defs(src):
    """RVA_X = 0x... 以及 AutoPet 风格 NAME = 0x..."""
    out = {}
    for m in re.finditer(r'\b(RVA_[A-Z0-9_]+)\s*=\s*(0x[0-9A-Fa-f]+)\s*;', src):
        out.setdefault(m.group(1), int(m.group(2), 16))
    return out


def parse_patchpoint_tables(src):
    """{ 0xRVA, len, { bytes }, "name" }"""
    out = []
    pat = re.compile(
        r'\{\s*(0x[0-9A-Fa-f]+)\s*,\s*(\d+)\s*,\s*\{([^}]*)\}\s*,\s*"([^"]*)"\s*\}')
    for m in pat.finditer(src):
        rva = int(m.group(1), 16)
        ln = int(m.group(2))
        try:
            bs = bytes(int(t.strip(), 0) for t in m.group(3).split(',') if t.strip())
        except ValueError:
            continue
        out.append(dict(rva=rva, length=ln, bytes=bs, name=m.group(4)))
    return out


LEN_ARG = r'(?:sizeof\s*\(\s*(\w+)\s*\)|(0x[0-9A-Fa-f]+|\d+)|(\w+))'


def parse_memcmp_pairs(src, arrays, rva_defs):
    """memcmp(p + RVA_X, kArray, N|sizeof(kArray)) -> (name, rva, bytes)"""
    pairs = []
    seen = set()

    def take(name, arr, m):
        if name not in rva_defs or arr not in arrays:
            return
        key = (name, arr)
        if key in seen:
            return
        n = None
        if m.group(1):                      # sizeof(arr2)
            if m.group(1) == arr:
                n = len(arrays[arr])
        elif m.group(2):
            n = int(m.group(2), 0)
        bs = arrays[arr]
        if n and n <= len(bs):
            bs = bs[:n]
        seen.add(key)
        pairs.append(dict(name=name, array=arr, rva=rva_defs[name], bytes=bs))

    pat = re.compile(
        r'memcmp\s*\(\s*[^,()]*?\(\s*[^,]*?\+\s*(RVA_[A-Z0-9_]+)\s*\)\s*,\s*(\w+)\s*,\s*'
        + LEN_ARG + r'\s*\)')
    for m in pat.finditer(src):
        take(m.group(1), m.group(2), m)

    pat2 = re.compile(
        r'memcmp\s*\(\s*(\w+)\s*,\s*[^,()]*?\(\s*[^,]*?\+\s*(RVA_[A-Z0-9_]+)\s*\)\s*,\s*'
        + LEN_ARG + r'\s*\)')
    for m in pat2.finditer(src):
        take(m.group(2), m.group(1), m)

    # 无 reinterpret_cast 包裹的简单形式
    pat3 = re.compile(
        r'memcmp\s*\(\s*[^,()]*?\+\s*(RVA_[A-Z0-9_]+)\s*,\s*(\w+)\s*,\s*'
        + LEN_ARG + r'\s*\)')
    for m in pat3.finditer(src):
        take(m.group(1), m.group(2), m)
    return pairs


def analyse(mod_dir, verbose=True):
    files = [f for f in os.listdir(mod_dir) if f.endswith(('.cpp', '.inl', '.h'))]
    text = ''
    for f in files:
        text += '\n' + open(os.path.join(mod_dir, f), encoding='utf-8', errors='replace').read()
    src = strip_comments(text)

    arrays = parse_arrays(src)
    rva_defs = parse_rva_defs(src)
    points = parse_patchpoint_tables(src)
    pairs = parse_memcmp_pairs(src, arrays, rva_defs)

    new = PE(NEW_EXE)

    rows = []
    # 1) PatchPoint 表（自带字节）
    for p in points:
        hits = new.find_all(p['bytes']) if p['bytes'] else []
        rows.append(dict(kind='patchpoint', name=p['name'], old=p['rva'],
                         length=p['length'], nbytes=len(p['bytes']),
                         hits=hits[:6], nhits=len(hits)))
    # 2) memcmp 配对
    for p in pairs:
        hits = new.find_all(p['bytes']) if p['bytes'] else []
        rows.append(dict(kind='memcmp', name=p['name'], old=p['rva'],
                         length=len(p['bytes']), nbytes=len(p['bytes']),
                         hits=hits[:6], nhits=len(hits), array=p['array']))

    # 3) 仅有地址的常量
    covered = set(r['name'] for r in rows)
    for name, val in sorted(rva_defs.items()):
        if name in covered:
            continue
        if not (TEXT_LO <= val < TEXT_HI):
            continue
        rows.append(dict(kind='addr-only', name=name, old=val, length=0,
                         nbytes=0, hits=[], nhits=-1))

    # 簇偏移
    deltas = {}
    for r in rows:
        if r['nhits'] == 1:
            d = r['hits'][0] - r['old']
            key = r['old'] >> 16
            deltas.setdefault(key, []).append(d)

    def dominant(rva):
        key = rva >> 16
        cands = []
        for k in (key, key - 1, key + 1):
            cands += deltas.get(k, [])
        if not cands:
            return None, 0
        from collections import Counter
        c = Counter(cands)
        d, n = c.most_common(1)[0]
        return d, n

    for r in rows:
        d, n = dominant(r['old'])
        r['cluster_delta'] = d
        r['cluster_votes'] = n
        if r['nhits'] == 1:
            r['suggest'] = r['hits'][0]
            r['method'] = 'unique-bytes'
            r['delta'] = r['hits'][0] - r['old']
        elif r['nhits'] == 0 and d is not None:
            r['suggest'] = r['old'] + d
            r['method'] = 'cluster-delta'
            r['delta'] = d
        elif r['nhits'] > 1:
            # 选与簇偏移一致的候选
            best = None
            for h in r['hits']:
                if d is not None and h - r['old'] == d:
                    best = h
                    break
            r['suggest'] = best if best is not None else r['hits'][0]
            r['method'] = 'multi-bytes'
            r['delta'] = r['suggest'] - r['old']
        else:
            r['suggest'] = r['old'] + d if d is not None else None
            r['method'] = 'cluster-only' if d is not None else 'unknown'
            r['delta'] = d

    if verbose:
        print(f'\n########## {os.path.basename(mod_dir.rstrip("/\\"))} ##########')
        from collections import Counter
        print('簇偏移统计:')
        for k in sorted(deltas):
            c = Counter(deltas[k])
            print(f'  0x{k:02x}xxxx: ' + ', '.join(f'{d:+#x}(x{n})' for d, n in c.most_common(4)))
        print(f'\n{"状态":<8}{"方法":<15}{"常量":<34}{"旧":>10}{"新":>10}{"Δ":>9}  证据')
        print('-' * 110)
        for r in sorted(rows, key=lambda x: (x['method'], x['old'])):
            d = r.get('delta')
            print(f'{str(r["nhits"]):<8}{r["method"]:<15}{r["name"]:<34}'
                  f'{r["old"]:#10x}{(r["suggest"] or 0):#10x}{(d if d is not None else 0):+#9x}'
                  f'  n={r["nbytes"]}B hits={r["nhits"]}')
    return rows


if __name__ == '__main__':
    d = sys.argv[1]
    rows = analyse(d)
    if '--json' in sys.argv:
        out = sys.argv[sys.argv.index('--json') + 1]
        json.dump(rows, open(out, 'w', encoding='utf-8'), indent=1)
        print('\nwritten', out)
