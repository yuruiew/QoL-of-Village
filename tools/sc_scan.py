import struct, pefile, capstone, sys

EXE = r'D:/Game/Steam/steamapps/common/Village in the Shade/village.exe'
pe = pefile.PE(EXE, fast_load=True)
RAW = open(EXE, 'rb').read()
IB = pe.OPTIONAL_HEADER.ImageBase
SECS = [(s.Name.rstrip(b'\0').decode(), s.VirtualAddress, s.PointerToRawData,
         s.Misc_VirtualSize, s.SizeOfRawData) for s in pe.sections]


def r2o(r):
    for n, va, po, vs, rs in SECS:
        if va <= r < va + max(vs, rs):
            d = r - va
            if d < rs:
                return po + d


def o2r(o):
    for n, va, po, vs, rs in SECS:
        if po <= o < po + rs:
            return va + (o - po)


def rd(r, n):
    o = r2o(r)
    return RAW[o:o + n] if o is not None else b''


MD = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
MD.detail = True


def wild(pat):
    """把签名中的 rel32/disp32 位置换成 None（通配）。"""
    out = list(pat)
    mask = [False] * len(pat)
    for ins in MD.disasm(bytes(pat), IB):
        off = ins.address - IB
        m = ins.mnemonic
        rel = m in ('call', 'jmp', 'loop', 'loope', 'loopne') or (m.startswith('j') and m != 'jmp')
        if rel and ins.size >= 5:
            for k in range(ins.size - 4, ins.size):
                if off + k < len(mask):
                    mask[off + k] = True
            continue
        for op in ins.operands:
            if op.type == capstone.x86.X86_OP_MEM and op.mem.base == capstone.x86.X86_REG_RIP:
                for k in range(ins.size - 4, ins.size):
                    if off + k < len(mask):
                        mask[off + k] = True
    for i, m in enumerate(mask):
        if m:
            out[i] = None
    return out, mask


def scan(name, pat, limit=20):
    w, mask = wild(pat)
    first = next(i for i, v in enumerate(w) if v is not None)
    fixed = bytes(v for v in w[first:] if v is not None)
    print(f'\n=== {name}  len={len(pat)}  fixed={len(fixed)}  wild={sum(mask)} ===')
    hits = []
    start = 0
    while True:
        j = RAW.find(fixed, start)
        if j < 0:
            break
        # 反推候选起点
        cand = j - sum(1 for v in w[:first] if v is None) - first
        # 更稳妥：把整段对齐回去
        cand = j - first
        if cand >= 0:
            seg = RAW[cand:cand + len(pat)]
            if len(seg) == len(pat):
                ok = all(w[i] is None or seg[i] == w[i] for i in range(len(pat)))
                if ok:
                    r = o2r(cand)
                    if r is not None:
                        hits.append(r)
        start = j + 1
    for h in hits[:limit]:
        print(f'   {h:#09x}  {rd(h, len(pat)).hex(" ")}')
    if len(hits) > limit:
        print(f'   ... +{len(hits)-limit} more')
    return hits


P_PLACEMENT = bytes([0x48, 0x8B, 0xC4, 0x44, 0x88, 0x48, 0x20, 0x55,
                     0x53, 0x56, 0x57, 0x41, 0x54, 0x41, 0x55])
P_LAND = bytes([0x48, 0x89, 0x5C, 0x24, 0x08, 0x48, 0x89, 0x74,
                0x24, 0x10, 0x57, 0x48, 0x83, 0xEC, 0x30])
P_OBJ = bytes([0x48, 0x89, 0x5C, 0x24, 0x08, 0x48, 0x89, 0x74,
               0x24, 0x18, 0x48, 0x89, 0x7C, 0x24, 0x20])
P_GEOM = bytes([0x48, 0x89, 0x5C, 0x24, 0x18, 0x57, 0x48, 0x81,
                0xEC, 0xC0, 0x00, 0x00, 0x00, 0x48, 0x8B, 0x05,
                0x2C, 0x5B, 0x95, 0x00])
P_WORLDKEY = bytes([0x48, 0x83, 0xEC, 0x28, 0x65, 0x48, 0x8B, 0x04,
                    0x25, 0x58, 0x00, 0x00, 0x00, 0xB9, 0x10, 0x00,
                    0x00, 0x00, 0x48, 0x8B, 0x00, 0x8B, 0x04, 0x01,
                    0x39, 0x05, 0x3E, 0x37])
P_RESOLVER = bytes([0x48, 0x89, 0x5C, 0x24, 0x08, 0x4C, 0x8B, 0xD9,
                    0x44, 0x0F, 0xB6, 0xD2, 0x48, 0xBB, 0xB3, 0x01])

R = {}
R['IS_PLACEMENT_GIMMICK'] = scan('placement-entry', P_PLACEMENT)
R['PLACEMENT_LAND_PREDICATE'] = scan('same-land-predicate', P_LAND)
R['PLACEMENT_OBJECT_PREDICATE'] = scan('existing-object-predicate', P_OBJ)
R['GEOMETRY_INTERSECTION_WRAPPER'] = scan('geometry-wrapper', P_GEOM)
R['CURRENT_WORLD_KEY'] = scan('current-world-key', P_WORLDKEY)
R['RESOLVE_GEOMETRY_STATUS'] = scan('geometry-resolver', P_RESOLVER)

print('\n\n===== SUMMARY =====')
for k, v in R.items():
    print(f'{k:34s} hits={len(v):3d}  {[hex(x) for x in v[:6]]}')
