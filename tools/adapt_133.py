# -*- coding: utf-8 -*-
"""把源码里的 RVA 常量 / 热配置默认值 / 期望字节数组更新到 build 27130486（v1.33）。
用法: python qol/work/adapt_133.py [--apply]
不带 --apply 只显示统计与前若干处差异。
"""
import os, re, sys, json

ROOT = r'E:/Develop/WorkBuddy/2026-12-05-23-54-00/qol/build/src'
sys.path.insert(0, r'E:/Develop/WorkBuddy/2026-12-05-23-54-00/qol/work')
from pewin import PE

pe = PE()
APPLY = '--apply' in sys.argv

# ============================================================
# 1) 各文件 RVA 映射: name -> new value
# ============================================================
MAP = {}

MAP['AutoFish/autofish.cpp'] = {
    'RVA_FISHING_COMMON_EXIT': 0x21E716,
    'RVA_FISHING_COMMON_EXIT_CONTINUE': 0x21E71D,
    'RVA_FISHING_UPDATE_EPILOGUE': 0x21E791,
    'RVA_FISHING_SUCCESS_COMPLETION_GATE': 0x21E5C7,
    'RVA_FISHING_SUCCESS_GATE_CONTINUE': 0x21E5CE,
    'RVA_FISHING_CANCEL_REQUEST': 0x21D133,
    'RVA_FISHING_CANCEL_REQUEST_CONTINUE': 0x21D13E,
    'RVA_FISHING_PHASE4_FINISH': 0x21E445,
    'RVA_FISHING_PHASE4_CLEANUP': 0x21E44E,
    'RVA_FISHING_PHASE4_NATIVE_CONTINUE': 0x21E44D,
    'RVA_FISHING_NATIVE_ACTION_FINISH': 0x2165F0,
    'RVA_FISHING_VTABLE': 0xE564D0,
    'RVA_FISHING_GAME_ROOT_SLOT': 0x1121190,
    'RVA_FISHING_SAVE_DATA_VTABLE': 0xE4A170,
    'RVA_FISHING_MONITOR_TARGET': 0x21CC00,
    'RVA_SUCCESS_EXIT_JUMP': 0x21E620,
    'RVA_DIRECT_NULL_EXIT': 0x21E5D1,
    'RVA_STATE_DISPATCH': 0x21CC50,
    'RVA_SUCCESS_PHASE': 0x21D924,
    'RVA_NO_TRASH_HOOK': 0x21F895,
    'RVA_NO_TRASH_CONTINUE': 0x21F89A,
    'RVA_NO_TRASH_SKIP_TARGET': 0x21F8E6,
}

MAP['AutoPet/autopet.cpp'] = {
    'LIVESTOCK_VTABLE': 0xE47550,
    'CREATURE_VTABLE': 0xE45508,
    'COM_UNIT_LIVESTOCK_VTABLE': 0xE54E78,
    'GAME_ROOT': 0x1121190,
    'LOVE_SETTER': 0x2AB2A0,
    'RATE_MODIFIER': 0x13EAE0,
    'STATUS_SETTER': 0x15C980,
}
# AutoPet 的热配置 key 带 rva_ 前缀
AUTOPET_KEYMAP = {('rva_' + k): v for k, v in MAP['AutoPet/autopet.cpp'].items()}

MAP['BirthdayReminder/birthdayreminder.cpp'] = {
    'RVA_CLOCK_LEA': 0x10C70E,
    'RVA_NPC_SEND_PRESENT': 0x4CACA0,
}

MAP['HuntOneShot/huntoneshot.cpp'] = {
    'RVA_VT_HUNT_LEA': 0xEA395,
    'RVA_CLOCK_LEA': 0x10C70E,
    'RVA_VT_HUNT': 0xE454B8,
    'RVA_GAME_ROOT': 0x1121190,
}

MAP['MineHelper/minehelper.cpp'] = {
    'RVA_MINE_CMP_IMM': 0x1ADB0D,
    'RVA_MINE_JNE1': 0x1ADB0E,
    'RVA_MINE_JNE2': 0x1ADB18,
    'RVA_CLOCK_LEA': 0x10C70E,
}

MAP['Scarecrow/scarecrow.cpp'] = {
    'RVA_IS_PLACEMENT_GIMMICK': 0x1E2410,
    'RVA_PLACEMENT_LAND_PREDICATE': 0x1EB5B0,
    'RVA_PLACEMENT_OBJECT_PREDICATE': 0x1E4450,
    'RVA_GEOMETRY_INTERSECTION_WRAPPER': 0x6EA050,
    'RVA_CURRENT_WORLD_KEY': 0xE96D0,
    'RVA_RESOLVE_GEOMETRY_STATUS': 0x6DD8C0,
}

# ---- MonsterMark ----
MM = {
    'RVA_NIGHT_MAP_REDRAW': 0x3035C0,
    'RVA_NIGHT_MAP_INITIALIZER_CALL': 0x2FF7A4,
    'RVA_NIGHT_MAP_VECTOR_READ': 0x30362C,
    'RVA_NIGHT_MAP_VECTOR_RANGE_LOAD': 0x30363A,
    'RVA_NIGHT_MAP_TASK_VTABLE': 0xE60CF8,
    'RVA_NIGHT_MAP_TASK_COL': 0xEFCB48,
    'RVA_NIGHT_MAP_TASK_TYPE': 0x10B8FB8,
    'RVA_NIGHT_MAP_TASK_INITIALIZE': 0x2F5E50,
    'RVA_NIGHT_MAP_STAMP_VTABLE': 0xE47F58,
    'RVA_NIGHT_MAP_STAMP_COL': 0xED4FC0,
    'RVA_NIGHT_MAP_STAMP_TYPE': 0x1094050,
    'RVA_NIGHT_MAP_STAMP_DESTROY': 0x11E970,
    'RVA_NIGHT_CREATURE_VTABLE': 0xE45508,
    'RVA_NIGHT_CREATURE_COL': 0xED0028,
    'RVA_NIGHT_CREATURE_TYPE': 0x10903F0,
    'RVA_NIGHT_CREATURE_DESTROY': 0xEA470,
    'RVA_NIGHT_CREATURE_CALLBACK_VTABLE': 0xE5C6B0,
    'RVA_NIGHT_CREATURE_CALLBACK_COL': 0xEF4820,
    'RVA_NIGHT_CREATURE_CALLBACK_COPY': 0x2984A0,
    'RVA_NIGHT_CREATURE_CALLBACK_INVOKE': 0x298490,
    'RVA_NIGHT_CREATURE_CALLBACK_DESTROY': 0xE0F90,
    'RVA_NIGHT_MAP_INFORMATION_VTABLE': 0xE53200,
    'RVA_NIGHT_MAP_INFORMATION_COL': 0xEE69B0,
    'RVA_NIGHT_MAP_INFORMATION_TYPE': 0x10A36E0,
    'RVA_NIGHT_COM_MAP_VTABLE': 0xE4EFB8,
    'RVA_NIGHT_COM_MAP_COL': 0xEE0038,
    'RVA_NIGHT_COM_MAP_TYPE': 0x109E8D8,
    'RVA_NIGHT_COM_MAP_SECONDARY_10': 0xE4ED60,
    'RVA_NIGHT_COM_MAP_SECONDARY_20': 0xE4F1A0,
    'RVA_NIGHT_COM_MAP_SECONDARY_248': 0xE4EDA8,
    'RVA_NIGHT_CREATURE_CONSTRUCTOR': 0xEA330,
    'RVA_NIGHT_CREATURE_DATA_BIND': 0xEA6CE,
    'RVA_NIGHT_CREATURE_ID_ACCESS': 0xEB01C,
    'RVA_NIGHT_CREATURE_ID_FORMAT': 0xE45030,
    'RVA_NIGHT_SPATIAL_SEARCH': 0x198040,
    'RVA_NIGHT_RAW_VECTOR_FREE': 0xBB650,
    'RVA_NIGHT_STATUS_UNIQUE_ID_GETTER': 0x11C8D0,
    'RVA_NIGHT_STATUS_POSITION_GETTER': 0x11C8E0,
    'RVA_NIGHT_MAP_AREA_RESOLVER': 0x171850,
    'RVA_NIGHT_MAP_AREA_RESOLVER_BOUNDS': 0x171973,
    'RVA_NIGHT_LIVE_AREA_RESOLVER': 0x1DA170,
    'RVA_NIGHT_MAP_AREA_PLAYER_CHAIN': 0x176591,
    'RVA_NIGHT_MAP_AREA_PLAYER_LIVE_CALL': 0x1765C6,
    'RVA_NIGHT_MAP_AREA_PLAYER_CALL': 0x1765DB,
    'RVA_NIGHT_MAP_AREA_STATUS_CHAIN': 0xE38F4,
    'RVA_NIGHT_MAP_AREA_STATUS_LIVE_CALL': 0xE391B,
    'RVA_NIGHT_MAP_AREA_STATUS_CALL': 0xE3930,
    'RVA_NIGHT_WORLD_TO_MAP': 0x227DD0,
    'RVA_NIGHT_VECTOR_ADD': 0xEA180,
    'RVA_NIGHT_WORLD_TO_MAP_CALL': 0x2F7E1A,
    'RVA_NIGHT_POSITION_GETTER_CALL': 0x2F7E04,
    'RVA_NIGHT_VECTOR_ADD_CALL': 0x2F7E6C,
    'RVA_NIGHT_MAP_STAMP_POSITION_COPY': 0x3037F6,
    'RVA_NIGHT_MAP_STAMP_NATIVE_LIMIT': 0x3037E2,
    'RVA_NIGHT_MAP_STAMP_ALLOCATION': 0x303810,
    'RVA_NIGHT_MAP_STAMP_LAYOUT_WRITES': 0x30384F,
    'RVA_NIGHT_MAP_STAMP_ATLAS_TYPE': 0x303664,
    'RVA_NIGHT_MAP_STAMP_SELECTION': 0x305A92,
    'RVA_NIGHT_STAMP_POSITION_READ': 0x3036D6,
    'RVA_NIGHT_STAMP_RENDER_ARGS': 0x30371E,
    'RVA_NIGHT_STAMP_RENDER_CALL': 0x303744,
    'RVA_NIGHT_STAMP_LOOP_ADVANCE': 0x303749,
    'RVA_NIGHT_STAMP_RENDERER': 0x75AA40,
    'RVA_NIGHT_RENDERER_R9_OVERWRITE': 0x75AAC2,
    'RVA_NIGHT_ENABLED_MEMBERSHIP_PROOF': 0x1956B2,
    'RVA_NIGHT_SPATIAL_OWNER_CHAIN': 0xE3503,
    'RVA_NIGHT_SPATIAL_OWNER_LOOKUP_CALL': 0xE351F,
    'RVA_NIGHT_SPATIAL_OWNER_LOOKUP': 0x1920A0,
    'RVA_NIGHT_SPATIAL_ADMISSION_WINDOW': 0xEF4A6,
    'RVA_NIGHT_SPATIAL_ADMISSION_CALL': 0xEF4B0,
    'RVA_NIGHT_SPATIAL_ADMISSION': 0x191E60,
    'RVA_NIGHT_SPATIAL_INDEX_INSERT_WINDOW': 0x191EBD,
    'RVA_NIGHT_SPATIAL_INDEX_INSERT_CALL': 0x191ECF,
    'RVA_NIGHT_SPATIAL_INDEX_INSERT': 0x11DB80,
    'RVA_NIGHT_MEMBERSHIP_ADMISSION_CALL': 0x195702,
    'RVA_NIGHT_MAP_DIVISOR': 0xA47468,
    'RVA_NIGHT_MAP_SCALE_ONE': 0xEB155C,
    'RVA_NIGHT_MAP_OFFSET_X': 0xEB1ACC,
    'RVA_NIGHT_MAP_OFFSET_Y': 0xEB1D74,
    'RVA_NIGHT_PLAYER_STATUS_VTABLE': 0xE49258,
    'RVA_NIGHT_PLAYER_STATUS_COL': 0xED6D38,
    'RVA_NIGHT_PLAYER_STATUS_TYPE': 0x1095A08,
    'RVA_NIGHT_EXACT_ANCHOR_SEARCH': 0x1D06C0,
    'RVA_NIGHT_MAP_HASH_LOOKUP': 0x1920A0,
    'RVA_NIGHT_SAVE_DATA_PTR': 0x1121190,
    # 以下保持原值（禁用/诊断路径）：GIMMICK_MGR 0x1129100, STATUS_SEARCH_BY_BASE_ID 0x261a00,
    # GAME_DB_PTR 0x1129100, SAVE_DATA_ACCESSOR/GEAR_ACCESSOR/MAP_FIND = 0
}
MAP['MonsterMark/night_map_markers.inl'] = dict(MM)

MAP['MonsterMark/monstermark.cpp'] = {
    'RVA_GAME_ROOT': 0x1121190,
}

# ============================================================
# 2) 期望字节数组（从新 exe 读取实际字节）
# key: (file, array_name) -> (new_rva, offset)
# ============================================================
ARR_SPEC = {
    ('AutoFish/autofish.cpp', 'expectedCommonExit'): (MAP['AutoFish/autofish.cpp']['RVA_FISHING_COMMON_EXIT'], 0),
    ('AutoFish/autofish.cpp', 'loopCommonExit'): (MAP['AutoFish/autofish.cpp']['RVA_FISHING_COMMON_EXIT'], 0),
    ('AutoFish/autofish.cpp', 'postCatchOriginal'): (MAP['AutoFish/autofish.cpp']['RVA_FISHING_PHASE4_FINISH'], 0),
    ('Scarecrow/scarecrow.cpp', 'kExpectedPlacement'): (MAP['Scarecrow/scarecrow.cpp']['RVA_IS_PLACEMENT_GIMMICK'], 0),
    ('Scarecrow/scarecrow.cpp', 'kExpectedLandPredicate'): (MAP['Scarecrow/scarecrow.cpp']['RVA_PLACEMENT_LAND_PREDICATE'], 0),
    ('Scarecrow/scarecrow.cpp', 'kExpectedObjectPredicate'): (MAP['Scarecrow/scarecrow.cpp']['RVA_PLACEMENT_OBJECT_PREDICATE'], 0),
    ('Scarecrow/scarecrow.cpp', 'kExpectedGeometryWrapper'): (MAP['Scarecrow/scarecrow.cpp']['RVA_GEOMETRY_INTERSECTION_WRAPPER'], 0),
    ('Scarecrow/scarecrow.cpp', 'kExpectedCurrentWorldKey'): (MAP['Scarecrow/scarecrow.cpp']['RVA_CURRENT_WORLD_KEY'], 0),
    ('Scarecrow/scarecrow.cpp', 'kExpectedResolver'): (MAP['Scarecrow/scarecrow.cpp']['RVA_RESOLVE_GEOMETRY_STATUS'], 0),
    ('MineHelper/minehelper.cpp', 'kSexpCmpSeq'): (MAP['MineHelper/minehelper.cpp']['RVA_MINE_CMP_IMM'] - 3, 0),
}

# MonsterMark: 从旧求解器 json 收集 (name, off, arr)
mmj = json.load(open(r'E:/Develop/WorkBuddy/2026-12-05-23-54-00/qol/work/mm_final2.json'))
arr_spec_mm = {}
for it in mmj['bytes']:
    nm, off, arr = it['name'], it['off'], it['arr']
    if nm not in MM:
        continue
    arr_spec_mm[arr] = (MM[nm] + off, off, nm)
for arr, (rva, off, nm) in arr_spec_mm.items():
    ARR_SPEC[('MonsterMark/night_map_markers.inl', arr)] = (rva, 0)

# 特例：offsetLoadExpected 在代码里是 base + 0x2F81E2 字面量（要一起换）
LITERALS = {
    'MonsterMark/night_map_markers.inl': [
        ('base + 0x2F81E2', 'base + 0x2F7E22'),
    ],
}
# 特例：AutoFish g_fishingPoints 的三个 RVA
FISH_POINT_REPL = [
    ('{ 0x3a9a6d, 6,', '{ 0x3a96ad, 6,'),
    ('{ 0x3a9aa4, 6,', '{ 0x3a96e4, 6,'),
    ('{ 0x21d97e, 2,', '{ 0x21d5be, 2,'),
]


def fmt_bytes(bs):
    lines = []
    for i in range(0, len(bs), 8):
        chunk = ', '.join(f'0x{b:02X}' for b in bs[i:i + 8])
        lines.append('        ' + chunk + ',')
    return '\n'.join(lines)


def update_file(rel, changes):
    path = os.path.join(ROOT, rel)
    text = open(path, encoding='utf-8').read()
    orig = text
    log = []

    # 2a) 声明值
    m = MAP.get(rel, {})
    for name, newval in m.items():
        pat = re.compile(
            r'(\b(?:static\s+)?(?:volatile\s+)?(?:constexpr\s+)?uintptr_t\s+'
            + re.escape(name)
            + r'\s*=\s*)(0x[0-9A-Fa-f]+)')
        def rep(mm):
            old = int(mm.group(2), 16)
            if old == newval:
                return mm.group(0)
            log.append(f'  decl {name}: {old:#x} -> {newval:#x}')
            return mm.group(1) + hex(newval)
        text = pat.sub(rep, text)

    # 2b) HotConfig_Register 默认值（按 key 名匹配）
    if rel == 'AutoPet/autopet.cpp':
        keymap = AUTOPET_KEYMAP
    else:
        keymap = m
    def rep_hot(mm):
        pre, key, val = mm.group(1), mm.group(2), mm.group(3)
        if key not in keymap:
            return mm.group(0)
        newval = keymap[key]
        old = int(val, 16)
        if old == newval:
            return mm.group(0)
        log.append(f'  hot {key}: {old:#x} -> {newval:#x}')
        return pre + hex(newval) + ')'
    text = re.sub(
        r'(HotConfig_Register\s*\(\s*"[^"]*"\s*,\s*\(void\*\)\s*&[A-Za-z0-9_:]+\s*,\s*"([A-Za-z0-9_]+)"\s*,\s*HOT_RVA\s*,\s*)(0x[0-9A-Fa-f]+)\s*\)',
        rep_hot, text)

    # 2c) 数组重写
    for (frel, arr), (rva, off) in ARR_SPEC.items():
        if frel != rel:
            continue
        pat = re.compile(
            r'(static\s+const\s+unsigned\s+char\s+' + re.escape(arr)
            + r'\s*\[[^\]]*\]\s*=\s*\{)(.*?)(\};)', re.S)
        mm = pat.search(text)
        if not mm:
            log.append(f'  !! ARRAY NOT FOUND {arr}')
            continue
        old_bytes = re.findall(r'0x([0-9A-Fa-f]{1,2})', mm.group(2))
        old_b = bytes(int(x, 16) for x in old_bytes)
        new_b = pe.rd(rva, len(old_b))
        if len(new_b) != len(old_b) or not new_b:
            log.append(f'  !! ARRAY LEN/READ bad {arr} @ {rva:#x} got {len(new_b)} want {len(old_b)}')
            continue
        if old_b == new_b:
            continue
        log.append(f'  arr {arr} @RVA {rva:#x}: {len(old_b)}B changed')
        text = text[:mm.start(2)] + '\n' + fmt_bytes(new_b) + '\n    ' + text[mm.end(2):]

    # 2d) 字面量
    for a, b in LITERALS.get(rel, []):
        if a in text:
            text = text.replace(a, b)
            log.append(f'  literal {a} -> {b}')

    if rel == 'AutoFish/autofish.cpp':
        for a, b in FISH_POINT_REPL:
            if a in text:
                text = text.replace(a, b)
                log.append(f'  point {a} -> {b}')

    if rel == 'MonsterMark/night_map_markers.inl':
        # v1.33: 旧的 47 个诊断 callback 地址早已失效（v1.32 起即指向非 vtable 数据）。
        # 新 exe 改用真实的 ScriptCommand MapSearchStatusInRect 回调（与
        # RVA_NIGHT_CREATURE_CALLBACK_VTABLE 相同；typeFilter=-1 时收集全部对象）。
        cb = MM['RVA_NIGHT_CREATURE_CALLBACK_VTABLE']
        old_all = re.search(r'static constexpr uintptr_t NIGHT_ALL_OBJECTS_CALLBACK_VTABLE = 0x[0-9A-Fa-f]+;', text)
        if old_all and ('0x%X' % cb) not in old_all.group(0):
            text = text[:old_all.start()] + f'static constexpr uintptr_t NIGHT_ALL_OBJECTS_CALLBACK_VTABLE = {cb:#x};' + text[old_all.end():]
            log.append(f'  NIGHT_ALL_OBJECTS_CALLBACK_VTABLE -> {cb:#x}')
        arr_pat = re.compile(r'(static constexpr uint32_t NIGHT_DIAG_CALLBACKS\[\] = \{)(.*?)(\};)', re.S)
        am = arr_pat.search(text)
        if am and ('0x%X' % cb) not in am.group(2):
            text = text[:am.start(2)] + f'\n    {cb:#x},\n' + text[am.end(2):]
            log.append(f'  NIGHT_DIAG_CALLBACKS -> [{cb:#x}]')
        if 'vtableRva == 0xE1C168' in text:
            text = text.replace('vtableRva == 0xE1C168',
                                'vtableRva == NIGHT_ALL_OBJECTS_CALLBACK_VTABLE')
            log.append('  diag all-objects compare -> NIGHT_ALL_OBJECTS_CALLBACK_VTABLE')

    if log:
        print(f'== {rel}  ({len(log)} edits)')
        for l in log:
            print(l)
    if APPLY and text != orig:
        open(path, 'w', encoding='utf-8').write(text)
        print(f'  WRITTEN {path}')
    return len(log)


total = 0
for rel in list(MAP.keys()):
    total += update_file(rel, None)
print('\nTOTAL edits:', total, 'apply=', APPLY)
