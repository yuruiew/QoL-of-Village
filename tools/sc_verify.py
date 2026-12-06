# -*- coding: utf-8 -*-
"""Scarecrow v1.32 门禁模拟：复刻 C++ 里的 memcmp 校验 + 指令边界检查"""
import re, struct, sys, pefile, capstone

SRC = r'E:/Develop/WorkBuddy/2026-12-05-23-54-00/qol/build/src/Scarecrow/scarecrow.cpp'
EXE = r'D:/Game/Steam/steamapps/common/Village in the Shade/village.exe'

src = open(SRC, encoding='utf-8').read()
src_nc = re.sub(r'/\*.*?\*/', ' ', src, flags=re.S)
src_nc = '\n'.join(l[:l.find('//')] if l.find('//') >= 0 else l for l in src_nc.split('\n'))

RVA = {}
for m in re.finditer(r'\b(RVA_[A-Z0-9_]+)\s*=\s*(0x[0-9A-Fa-f]+)\s*;', src_nc):
    RVA[m.group(1)] = int(m.group(2), 16)
OFF = {}
for m in re.finditer(r'\b(GIMMICK_[A-Z0-9_]+)\s*=\s*(0x[0-9A-Fa-f]+)\s*;', src_nc):
    OFF[m.group(1)] = int(m.group(2), 16)
ARR = {}
for m in re.finditer(r'unsigned\s+char\s+(\w+)\s*\[(\d+)\]\s*=\s*\{(.*?)\}\s*;', src_nc, re.S):
    vals = [int(t.strip(), 0) for t in m.group(3).split(',') if t.strip()]
    ARR[m.group(1)] = bytes(vals)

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


def rd(r, n):
    o = r2o(r)
    return RAW[o:o + n] if o is not None else b''


MD = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
MD.detail = True

fails = []
oks = 0


def check(cond, msg):
    global oks
    if cond:
        oks += 1
    else:
        fails.append(msg)
        print('  FAIL:', msg)


# ---- 1. RVA 非零且落在 .text ----
print('=== 1. RVA 落点 ===')
for name, v in sorted(RVA.items()):
    if v == 0:
        print(f'  skip {name} (0 = 未使用)')
        continue
    sec = next((s[0] for s in SECS if s[1] <= v < s[1] + max(s[3], s[4])), '?')
    print(f'  {name:38s} {v:#09x}  {sec}')
    check(sec == '.text', f'{name} 不在 .text (在 {sec})')

# ---- 2. 期望字节校验（复刻 C++ memcmp）----
print('\n=== 2. 期望字节 memcmp ===')
MAP = {
    'kExpectedPlacement': 'RVA_IS_PLACEMENT_GIMMICK',
    'kExpectedLandPredicate': 'RVA_PLACEMENT_LAND_PREDICATE',
    'kExpectedObjectPredicate': 'RVA_PLACEMENT_OBJECT_PREDICATE',
    'kExpectedGeometryWrapper': 'RVA_GEOMETRY_INTERSECTION_WRAPPER',
    'kExpectedCurrentWorldKey': 'RVA_CURRENT_WORLD_KEY',
    'kExpectedResolver': 'RVA_RESOLVE_GEOMETRY_STATUS',
}
for arr, rva_name in MAP.items():
    a = RVA[rva_name]
    exp = ARR[arr]
    got = rd(a, len(exp))
    ok = got == exp
    check(ok, f'{arr} @ {a:#x} 字节不符\n      期望 {exp.hex(" ")}\n      实际 {got.hex(" ")}')
    print(f'  {arr:28s} @ {a:#09x} len={len(exp):2d} {"OK" if ok else "MISMATCH"}')

# ---- 3. hook 点指令边界 ----
print('\n=== 3. hook 点指令边界（trampoline 必须是整指令）===')
HOOKS = [
    ('placement-entry', 'RVA_IS_PLACEMENT_GIMMICK', len(ARR['kExpectedPlacement'])),
    ('same-land-predicate', 'RVA_PLACEMENT_LAND_PREDICATE', len(ARR['kExpectedLandPredicate'])),
    ('existing-object-predicate', 'RVA_PLACEMENT_OBJECT_PREDICATE', len(ARR['kExpectedObjectPredicate'])),
]
for label, rva_name, length in HOOKS:
    a = RVA[rva_name]
    ins = list(MD.disasm(rd(a, length + 16), IB + a))
    total = 0
    cut_ok = False
    rip_rel = False
    for x in ins:
        if total + x.size > length:
            break
        total += x.size
        if x.mnemonic in ('call', 'jmp') or (x.mnemonic.startswith('j')):
            rip_rel = True
        for op in x.operands:
            if op.type == capstone.x86.X86_OP_MEM and op.mem.base == capstone.x86.X86_REG_RIP:
                rip_rel = True
    cut_ok = (total == length)
    check(cut_ok, f'{label}: 前 {length}B 未落在指令边界（覆盖 {total}B）')
    check(not rip_rel, f'{label}: 前 {length}B 内含 RIP 相对/相对跳转 → trampoline 会失效')
    print(f'  {label:26s} 覆盖 {total}B / 需要 {length}B  '
          f'{"边界OK" if cut_ok else "边界错"}  {"含RIP" if rip_rel else "无RIP"}')

# ---- 4. 几何回调：5 字节 hook 首条指令 ----
print('\n=== 4. 几何回调 5 字节 hook ===')
a = RVA['RVA_GEOMETRY_INTERSECTION_WRAPPER']
first = next(iter(MD.disasm(rd(a, 16), IB + a)), None)
check(first is not None and first.size >= 5, f'geometry 首指令不足 5 字节: {first.size if first else 0}')
if first:
    print(f'  首指令 {first.mnemonic} {first.op_str}  size={first.size}  '
          f'{"OK" if first.size >= 5 else "TOO SHORT"}')

# ---- 5. 结构偏移合理性 ----
print('\n=== 5. 结构偏移 ===')
print(f'  GIMMICK_DATA_HOLDER_OFFSET = {OFF.get("GIMMICK_DATA_HOLDER_OFFSET", 0):#x}')
print(f'  GIMMICK_MODULE_NAME_OFFSET = {OFF.get("GIMMICK_MODULE_NAME_OFFSET", 0):#x}')
check(OFF.get('GIMMICK_DATA_HOLDER_OFFSET') == 0x240, 'holder 偏移不是 0x240')

# ---- 6. 交叉验证：调用点语义 ----
print('\n=== 6. 交叉验证（游戏自身调用点）===')
# 6a. RVA_CURRENT_WORLD_KEY 必须是被 call 后立即 mov edx,eax 的无参函数
wk = RVA['RVA_CURRENT_WORLD_KEY']
hits = 0
for i in range(len(RAW) - 8):
    if RAW[i] != 0xE8:
        continue
    d = struct.unpack('<i', RAW[i + 1:i + 5])[0]
    r = None
    for n, va, po, vs, rs in SECS:
        if po <= i < po + rs:
            r = va + (i - po)
            break
    if r is not None and r + 5 + d == wk:
        hits += 1
check(hits >= 10, f'CURRENT_WORLD_KEY 调用点太少 ({hits})')
print(f'  current-world-key 被调用 {hits} 处（无参访问器，符合预期）')

# 6b. RESOLVE 的调用点后必须出现 [rax] 然后 [..+0x240]
res = RVA['RVA_RESOLVE_GEOMETRY_STATUS']
found_chain = False
for i in range(len(RAW) - 8):
    if RAW[i] != 0xE8:
        continue
    d = struct.unpack('<i', RAW[i + 1:i + 5])[0]
    r = None
    for n, va, po, vs, rs in SECS:
        if po <= i < po + rs:
            r = va + (i - po)
            break
    if r is not None and r + 5 + d == res:
        tail = rd(r + 5, 20)
        if tail[:3] == b'\x48\x8b\x00' and b'\x48\x8b\x80\x40\x02' in tail:
            found_chain = True
            break
check(found_chain, 'RESOLVE 调用点后未找到 [[rax]]+0x240 链（可能选错函数）')
print(f'  resolve-geometry-status → [[rax]]+0x240 链: {"找到" if found_chain else "未找到"}')

print(f'\n===== 结果：{oks} 项通过，{len(fails)} 项失败 =====')
sys.exit(0 if not fails else 1)
