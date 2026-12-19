# -*- coding: utf-8 -*-
"""复刻 MonsterMark InstallNightMapMarkers 的 semanticsOk 逐项检查（对当前源码 + 新 exe）"""
import re, sys, struct
sys.path.insert(0, r'E:/Develop/WorkBuddy/2026-12-05-23-54-00/qol/work')
from pewin import PE

SRC = r'E:/Develop/WorkBuddy/2026-12-05-23-54-00/qol/build/src/MonsterMark/night_map_markers.inl'
pe = PE(); raw = pe.raw; IB = pe.base
src = open(SRC, encoding='utf-8').read()
# strip comments for parsing
src_nc = re.sub(r'/\*.*?\*/', ' ', src, flags=re.S)
src_nc = '\n'.join(l[:l.find('//')] if l.find('//') >= 0 else l for l in src_nc.split('\n'))

RVA = {}
for m in re.finditer(r'\b(RVA_[A-Z0-9_]+)\s*=\s*(0x[0-9A-Fa-f]+)\s*;', src_nc):
    RVA[m.group(1)] = int(m.group(2), 16)

ARR = {}
for m in re.finditer(r'unsigned\s+char\s+(\w+)\s*\[\s*(\d*)\s*\]\s*=\s*\{(.*?)\}\s*;', src_nc, re.S):
    name, body = m.group(1), m.group(3)
    vals = []
    for t in body.split(','):
        t = t.strip()
        if not t: continue
        vals.append(int(t, 0))
    ARR[name] = bytes(vals)

def rd(rva, n):
    return pe.rd(rva, n)

fail = 0
def chk(label, ok, extra=''):
    global fail
    if not ok: fail += 1
    print(('PASS ' if ok else 'FAIL ') + label + ((' ' + extra) if extra else ''))

# ---- memcmp checks in source order (pattern: base + RVA_... , ARRAY)
pat = re.compile(r'memcmp\(\s*reinterpret_cast<void\*>\(base\s*\+\s*([^)]+?)\)\s*,\s*(\w+)\s*,\s*(?:sizeof\(\2\)|[^)]+)\)\s*==\s*0')
seen = set()
for m in pat.finditer(src_nc):
    off_expr, arr = m.group(1).strip(), m.group(2)
    if arr not in ARR:
        print('?? array not parsed', arr, 'expr', off_expr); continue
    mm = re.search(r'(RVA_[A-Z0-9_]+)', off_expr)
    if mm and re.fullmatch(r'RVA_[A-Z0-9_]+', off_expr):
        rva = RVA.get(mm.group(1))
    else:
        hm = re.fullmatch(r'\s*0x([0-9A-Fa-f]+)\s*', off_expr)
        rva = int(hm.group(1), 16) if hm else None
    if rva is None:
        print('?? expr', off_expr, arr); continue
    # strip optional +0x0d suffix (handled separately)
    act = rd(rva, len(ARR[arr]))
    ok = act == ARR[arr]
    chk(f'memcmp {arr} @ {rva:#x} ({len(ARR[arr])}B) [{off_expr}]', ok,
        '' if ok else f'\n   exp {ARR[arr].hex()}\n   act {act.hex()}')

# membership +0x0d
rva = RVA['RVA_NIGHT_ENABLED_MEMBERSHIP_PROOF'] + 0x0d
act = rd(rva, len(ARR['membershipExpected']))
chk('memcmp membershipExpected @ +0x0d', act == ARR['membershipExpected'],
    '' if act == ARR['membershipExpected'] else f'\n   exp {ARR["membershipExpected"].hex()}\n   act {act.hex()}')

# ---- CodeDirectCallTargets checks in semanticsOk
print('\n--- CodeDirectCallTargets ---')
for m in re.finditer(r'CodeDirectCallTargets\(base \+ (RVA_[A-Z0-9_]+),\s*base \+ (RVA_[A-Z0-9_]+)\)', src_nc):
    a, b = RVA[m.group(1)], RVA[m.group(2)]
    site = pe.rd(a, 5)
    ok = len(site) == 5 and site[0] == 0xE8 and (a + 5 + struct.unpack('<i', site[1:5])[0]) == b
    chk(f'call {m.group(1)}({a:#x}) -> {m.group(2)}({b:#x})', ok, '' if ok else site.hex())

print('\n--- NightCheckType ---')
for m in re.finditer(r'NightCheckType\(base,\s*(RVA_[A-Z0-9_]+),\s*(RVA_[A-Z0-9_]+),\s*(RVA_[A-Z0-9_]+),\s*"([^"]+)"\)', src_nc):
    vt, col, ty, nm = RVA[m.group(1)], RVA[m.group(2)], RVA[m.group(3)], m.group(4)
    back = pe.u64(vt - 8) - IB
    td = pe.u32(col + 0xC)
    cname = pe.rd(td + 0x10, len(nm) + 1).rstrip(b'\0').decode('latin1', 'replace')
    ok = back == col and cname == nm
    chk(f'NightCheckType {m.group(1)} vt={vt:#x} col={col:#x} td={ty:#x} {nm}', ok,
        '' if ok else f'back={back:#x} name={cname!r}')

# ---- callback vtable linkage + slots
print('\n--- vtable slots / linkage ---')
cv = RVA['RVA_NIGHT_CREATURE_CALLBACK_VTABLE']
chk('callback col link', pe.u64(cv - 8) - IB == RVA['RVA_NIGHT_CREATURE_CALLBACK_COL'], hex(pe.u64(cv-8)-IB))
for slot, key in [(0, 'RVA_NIGHT_CREATURE_CALLBACK_COPY'), (2, 'RVA_NIGHT_CREATURE_CALLBACK_INVOKE'), (4, 'RVA_NIGHT_CREATURE_CALLBACK_DESTROY')]:
    v = pe.u64(cv + 8 * slot) - IB
    chk(f'callback slot{slot} == {key} ({RVA[key]:#x})', v == RVA[key], f'actual {v:#x}')
v = pe.u64(RVA['RVA_NIGHT_MAP_STAMP_VTABLE']) - IB
chk('stamp slot0 == RVA_NIGHT_MAP_STAMP_DESTROY', v == RVA['RVA_NIGHT_MAP_STAMP_DESTROY'], hex(v))
v = pe.u64(RVA['RVA_NIGHT_CREATURE_VTABLE']) - IB
chk('creature slot0 == RVA_NIGHT_CREATURE_DESTROY', v == RVA['RVA_NIGHT_CREATURE_DESTROY'], hex(v))
v = pe.u64(RVA['RVA_NIGHT_MAP_TASK_VTABLE'] + 8 * 29) - IB
chk('task slot29 == RVA_NIGHT_MAP_TASK_INITIALIZE', v == RVA['RVA_NIGHT_MAP_TASK_INITIALIZE'], hex(v))
# string check
s = pe.rd(RVA['RVA_NIGHT_CREATURE_ID_FORMAT'], len('pop_sensor_%s') + 1)
chk('id format string "pop_sensor_%s"', s == b'pop_sensor_%s\0', repr(s))

print('\nFAILED COUNT =', fail)
