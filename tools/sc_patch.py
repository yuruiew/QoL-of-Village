# -*- coding: utf-8 -*-
"""Scarecrow v1.0.14 → v1.32 (build 26775982) 重定位补丁"""
import re, shutil, os, sys, datetime

P = r'E:/Develop/WorkBuddy/2026-12-05-23-54-00/qol/build/src/Scarecrow/scarecrow.cpp'
BAK = P + '.bak_' + datetime.datetime.now().strftime('%Y%m%d_%H%M%S')
shutil.copy2(P, BAK)
print('backup ->', os.path.basename(BAK))

s = open(P, encoding='utf-8').read()
orig = s

def sub1(old, new, label):
    global s
    assert s.count(old) == 1, f'{label}: count={s.count(old)}'
    s = s.replace(old, new)
    print(f'  ok  {label}')

# ---------- 1. RVA 常量 ----------
RVAS = [
    ('RVA_IS_PLACEMENT_GIMMICK',          0x1E1270, 0x1E27D0),
    ('RVA_PLACEMENT_LAND_PREDICATE',      0x1E9ED0, 0x1EB970),
    ('RVA_PLACEMENT_OBJECT_PREDICATE',    0x1E32B0, 0x1E4810),
    ('RVA_GEOMETRY_INTERSECTION_WRAPPER', 0x6E7500, 0x6EA400),
    ('RVA_CURRENT_WORLD_KEY',             0xE9070,  0xE9A90),
    ('RVA_RESOLVE_GEOMETRY_STATUS',       0x6DAC70, 0x6DDC70),
]
for name, old, new in RVAS:
    m = re.search(r'(static volatile uintptr_t ' + name + r' = )0x[0-9A-Fa-f]+(;)', s)
    assert m, name
    s = s[:m.start()] + f'{m.group(1)}0x{new:x}{m.group(2)}' + s[m.end():]
    print(f'  ok  {name}: 0x{old:x} -> 0x{new:x}')

# 未使用的 vtable 槽：显式置 0
m = re.search(r'(static volatile uintptr_t RVA_GEOMETRY_CALLBACK_VTABLE_SLOT = )0x[0-9A-Fa-f]+(;)', s)
assert m
s = s[:m.start()] + f'{m.group(1)}0x0;  // v1.32 起不再使用（几何回调改为函数体 hook）' + s[m.end():]
print('  ok  RVA_GEOMETRY_CALLBACK_VTABLE_SLOT -> 0')

# ---------- 2. HotConfig 默认值 ----------
for name, old, new in RVAS:
    pat = re.compile(r'(HotConfig_Register\("scarecrow", \(void\*\)&' + name +
                     r', "' + name + r'", HOT_RVA, )0x[0-9A-Fa-f]+(\);)')
    assert pat.search(s), name
    s = pat.sub(lambda m: f'{m.group(1)}0x{new:x}{m.group(2)}', s)
print('  ok  HotConfig 默认值同步')

# 移除未使用槽的热配置注册（避免 "reject insane RVA 0x0" 噪音）
old_reg = ('    HotConfig_Register("scarecrow", (void*)&RVA_GEOMETRY_CALLBACK_VTABLE_SLOT, '
           '"RVA_GEOMETRY_CALLBACK_VTABLE_SLOT", HOT_RVA, 0xE74D58);\n')
assert s.count(old_reg) == 1
s = s.replace(old_reg, '')
print('  ok  移除 RVA_GEOMETRY_CALLBACK_VTABLE_SLOT 注册')

# ---------- 3. 期望字节数组 ----------
NEW_ARR = {
 'kExpectedPlacement': (15, [0x48,0x8B,0xC4,0x44,0x88,0x48,0x20,0x55,
                             0x53,0x56,0x57,0x41,0x54,0x41,0x55]),
 'kExpectedLandPredicate': (15, [0x48,0x89,0x5C,0x24,0x08,0x48,0x89,0x74,
                                 0x24,0x10,0x57,0x48,0x83,0xEC,0x30]),
 'kExpectedObjectPredicate': (15, [0x48,0x89,0x5C,0x24,0x08,0x48,0x89,0x74,
                                   0x24,0x18,0x48,0x89,0x7C,0x24,0x20]),
 'kExpectedGeometryWrapper': (20, [0x48,0x89,0x5C,0x24,0x18,0x57,0x48,0x81,
                                   0xEC,0xC0,0x00,0x00,0x00,0x48,0x8B,0x05,
                                   0x2C,0x6C,0x95,0x00]),
 'kExpectedCurrentWorldKey': (28, [0x48,0x83,0xEC,0x28,0x65,0x48,0x8B,0x04,
                                   0x25,0x58,0x00,0x00,0x00,0xB9,0x10,0x00,
                                   0x00,0x00,0x48,0x8B,0x00,0x8B,0x04,0x01,
                                   0x39,0x05,0x42,0x71]),
 'kExpectedResolver': (16, [0x48,0x89,0x5C,0x24,0x08,0x4C,0x8B,0xD9,
                            0x44,0x0F,0xB6,0xD2,0x48,0xBB,0xB3,0x01]),
}
for name, (n, vals) in NEW_ARR.items():
    lines = []
    for i in range(0, n, 8):
        chunk = vals[i:i+8]
        lines.append('        ' + ', '.join(f'0x{v:02X}' for v in chunk) + ',')
    body = '\n'.join(lines)
    pat = re.compile(r'(static const unsigned char ' + name + r'\[\d+\] = \{)(.*?)(\};)',
                     re.S)
    m = pat.search(s)
    assert m, name
    s = s[:m.start()] + f'static const unsigned char {name}[{n}] = {{\n{body}{m.group(3)}' + s[m.end():]
    print(f'  ok  {name}[{n}] 重新生成')

# ---------- 4. 模块名偏移自适应 ----------
anchor = '''    void* data = *reinterpret_cast<void**>(holder);
    if (!data || !IsReadable(data, GIMMICK_MODULE_NAME_OFFSET + sizeof(void*)))
        return GimmickKind::Unresolved;

    const char* moduleName = *reinterpret_cast<const char**>(
        reinterpret_cast<uintptr_t>(data) + GIMMICK_MODULE_NAME_OFFSET);
    if (!moduleName || !IsReadable(moduleName, 32))
        return GimmickKind::Unresolved;

    GimmickKind kind = GimmickKind::Other;
    if (strcmp(moduleName, "gimmick_scarecrow") == 0)
        kind = GimmickKind::Scarecrow;
    else if (strcmp(moduleName, "gimmick_sprinkler") == 0)
        kind = GimmickKind::Sprinkler;
'''
new_block = '''    void* data = *reinterpret_cast<void**>(holder);
    if (!data || !IsReadable(data, sizeof(void*)))
        return GimmickKind::Unresolved;

    // 模块名偏移随版本漂移（v1.20=0xD8 / v1.30=0xE0），且无可靠静态锚点。
    // 改为在候选偏移里找"以 gimmick_ 开头的可读字符串"——命中即用，并随 holder
    // 一起进缓存，因此每个 holder 只做一次探测。找不到时按 Other 处理（安全降级）。
    static const uintptr_t kNameOffsetFallbacks[] = {
        0x0E0, 0x0D8, 0x0E8, 0x0F0, 0x100, 0x0C8,
    };
    GimmickKind kind = GimmickKind::Other;
    bool nameResolved = false;
    uintptr_t probe[1 + sizeof(kNameOffsetFallbacks) / sizeof(kNameOffsetFallbacks[0])];
    unsigned probeCount = 0;
    probe[probeCount++] = GIMMICK_MODULE_NAME_OFFSET;
    for (uintptr_t candidate : kNameOffsetFallbacks) {
        bool duplicate = false;
        for (unsigned i = 0; i < probeCount; ++i) {
            if (probe[i] == candidate) { duplicate = true; break; }
        }
        if (!duplicate) probe[probeCount++] = candidate;
    }
    for (unsigned i = 0; i < probeCount; ++i) {
        const uintptr_t offset = probe[i];
        if (!IsReadable(reinterpret_cast<void*>(
                            reinterpret_cast<uintptr_t>(data) + offset),
                        sizeof(void*)))
            continue;
        const char* moduleName = *reinterpret_cast<const char**>(
            reinterpret_cast<uintptr_t>(data) + offset);
        if (!moduleName || !IsReadable(moduleName, 16)) continue;
        if (strncmp(moduleName, "gimmick_", 8) != 0) continue;
        if (strcmp(moduleName, "gimmick_scarecrow") == 0)
            kind = GimmickKind::Scarecrow;
        else if (strcmp(moduleName, "gimmick_sprinkler") == 0)
            kind = GimmickKind::Sprinkler;
        else
            kind = GimmickKind::Other;
        nameResolved = true;
        break;
    }
    if (!nameResolved) kind = GimmickKind::Other;
'''
sub1(anchor, new_block, 'IdentifyGimmick 模块名自适应')

# ---------- 5. 头部注释 ----------
sub1('// scarecrow.cpp —— 稻草人与洒水器重叠 (v1.0.8 正式版)',
     '// scarecrow.cpp —— 稻草人与洒水器重叠 (v1.0.16 / build 26775982)',
     '标题')

sub1('''// 4 个 hook：
//   1. placement-entry        (RVA 0x1DE1A0)  主入口，检测当前放置物是否稻草人
//   2. same-land-predicate     (RVA 0x1E6E00)  同地块碰撞检测
//   3. existing-object-predicate (RVA 0x1E01E0) 已有物体碰撞检测
//   4. geometry-intersection-callback (vtable slot 0xE74D58 → RVA 0x6D0290) 几何相交回调
//
// 自动生效，无需按键。
// 适配 build 25311578 / v1.20。''',
     '''// 4 个 hook（v1.32 地址）：
//   1. placement-entry            0x1E27D0  CMapInformation::isPlacementGimmick
//   2. same-land-predicate        0x1EB970  lambda_2@isPlacementGimmick 的 _Do_call
//   3. existing-object-predicate  0x1E4810  lambda_3@isPlacementGimmick 的共享判定体
//   4. geometry-intersection-cb   0x6EA400  几何相交回调（5 字节 hook）
//   辅助：current-world-key 0xE9A90 / resolve-geometry-status 0x6DDC70（FNV-1a 查表）
//
// 自动生效，无需按键。
// 适配 build 26775982 / v1.32（v1.30 之前为 build 25311578 / v1.20）。''',
     '头部 hook 说明')

sub1('// 常量（build 25311578 / v1.20）', '// 常量（build 26775982 / v1.32）', '常量区标题')

sub1('static volatile uintptr_t GIMMICK_MODULE_NAME_OFFSET = 0x0E0;  // v1.20: 0xD8→0xE0',
     'static volatile uintptr_t GIMMICK_MODULE_NAME_OFFSET = 0x0E0;  // 首选偏移；运行期会做多偏移自校验',
     '模块名偏移注释')

# ---------- 6. 版本日志 ----------
s = s.replace('Log("[Scarecrow] mod_init 开始");',
              'Log("[Scarecrow] mod_init 开始（build 26775982 / v1.32）");')
s = s.replace('Log("[Scarecrow] 游戏版本不匹配（非 v1.20 build 25311578）→ 本 MOD 不启用\\n");',
              'Log("[Scarecrow] 游戏版本不匹配（非 build 26775982 / v1.32）→ 本 MOD 不启用\\n");')

assert s != orig
open(P, 'w', encoding='utf-8', newline='\n').write(s)
print('\nwritten', len(s), 'chars')
