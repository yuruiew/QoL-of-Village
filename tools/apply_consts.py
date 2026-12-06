#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""把 v1.30(25640656) 常量改成 v1.32(26775982) —— 仅限已逐点验证的项"""
import re, sys, os

ROOT = r'E:/Develop/WorkBuddy/2026-12-05-23-54-00/qol/build/src'

# name -> (old, new)   每个 name 在文件里必须恰好出现 1 次
MAPS = {
 'AutoFish/autofish.cpp': [
    ('RVA_FISHING_COMMON_EXIT',            0x21D036, 0x21EAD6),
    ('RVA_FISHING_COMMON_EXIT_CONTINUE',   0x21D03D, 0x21EADD),
    ('RVA_FISHING_UPDATE_EPILOGUE',        0x21D0B1, 0x21EB51),
    ('RVA_FISHING_SUCCESS_COMPLETION_GATE',0x21CEE7, 0x21E987),
    ('RVA_FISHING_SUCCESS_GATE_CONTINUE',  0x21CEEE, 0x21E98E),
    ('RVA_FISHING_CANCEL_REQUEST',         0x21BA53, 0x21D4F3),
    ('RVA_FISHING_CANCEL_REQUEST_CONTINUE',0x21BA5E, 0x21D4FE),
    ('RVA_FISHING_PHASE4_FINISH',          0x21CD65, 0x21E805),
    ('RVA_FISHING_PHASE4_CLEANUP',         0x21CD6E, 0x21E80E),
    ('RVA_FISHING_PHASE4_NATIVE_CONTINUE', 0x21CD6D, 0x21E80D),
    ('RVA_FISHING_NATIVE_ACTION_FINISH',   0x214F10, 0x2169B0),
    ('RVA_FISHING_MONITOR_TARGET',         0x21B520, 0x21CFC0),
    ('RVA_STATE_DISPATCH',                 0x21B570, 0x21D010),
    ('RVA_SUCCESS_PHASE',                  0x21C244, 0x21DCE4),
    ('RVA_DIRECT_NULL_EXIT',               0x21CEF1, 0x21E991),
    ('RVA_SUCCESS_EXIT_JUMP',              0x21CF40, 0x21E9E0),
    ('RVA_NO_TRASH_HOOK',                  0x21E1B5, 0x21FC55),
    ('RVA_NO_TRASH_CONTINUE',              0x21E1BA, 0x21FC5A),
    ('RVA_NO_TRASH_SKIP_TARGET',           0x21E206, 0x21FCA6),
    ('RVA_FISHING_VTABLE',                 0xE53230, 0xE56690),
    ('RVA_FISHING_GAME_ROOT_SLOT',         0x111CC90, 0x11210A0),
 ],
 'AutoPet/autopet.cpp': [
    ('LIVESTOCK_VTABLE',           0xE44350, 0xE47820),
    ('CREATURE_VTABLE',            0xE42340, 0xE455B8),
    ('COM_UNIT_LIVESTOCK_VTABLE',  0xE51C18, 0xE54EF8),
    ('GAME_ROOT',                  0x111CC90, 0x11210A0),
    ('LOVE_SETTER',                0x2A9960, 0x2AB660),
    ('RATE_MODIFIER',              0x13DD30, 0x13EDB0),
    ('STATUS_SETTER',              0x15B9A0, 0x15CD40),
 ],
 'MineHelper/minehelper.cpp': [
    ('RVA_MINE_CMP_IMM', 0x1ACACD, 0x1ADECD),
    ('RVA_MINE_JNE1',    0x1ACACE, 0x1ADECE),
    ('RVA_MINE_JNE2',    0x1ACAD8, 0x1ADED8),
    ('RVA_CLOCK_LEA',    0xE2EA3,  0x10CACE),
 ],
 'HuntOneShot/huntoneshot.cpp': [
    ('RVA_VT_HUNT_LEA', 0xE9D35,  0xEA755),
    ('RVA_CLOCK_LEA',   0xE2EA3,  0x10CACE),
    ('RVA_VT_HUNT',     0xE422D8, 0xE45568),
    ('RVA_GAME_ROOT',   0x111CC90, 0x11210A0),
 ],
 'BirthdayReminder/birthdayreminder.cpp': [
    ('RVA_CLOCK_LEA', 0xE2EA3, 0x10CACE),
 ],
}

# AutoFish 静态检查表（3 个 NOP 点）
FISHING_POINTS = [
    (0x3a75fd, 0x3a9a6d, 'minigame settle-gate'),
    (0x3a7634, 0x3a9aa4, 'note-hit check'),
    (0x21bede, 0x21d97e, 'auto reel-in'),
]


def patch_names(path, items):
    src = open(path, encoding='utf-8', errors='strict').read()
    report = []
    for name, old, new in items:
        pat = re.compile(r'(\b' + name + r'\s*=\s*)0x%X\b' % old, re.I)
        ms = list(pat.finditer(src))
        if len(ms) != 1:
            # 也允许 defVal 里的同名出现（HotConfig_Register 第 5 参数）
            pat2 = re.compile(r'(\b' + name + r'",\s*HOT_RVA,\s*)0x%X\b' % old, re.I)
            ms2 = list(pat2.finditer(src))
            if len(ms) == 0 and len(ms2) == 1:
                src = pat2.sub(lambda m: m.group(1) + ('0x%X' % new), src)
                report.append((name, old, new, 'defval'))
                continue
            print(f'  !! {name}: 期望 1 处 0x{old:X}，实际 {len(ms)} 处（defval {len(ms2)}）')
            return None, report
        src = pat.sub(lambda m: m.group(1) + ('0x%X' % new), src)
        report.append((name, old, new, 'var'))
    open(path, 'w', encoding='utf-8', newline='').write(src)
    return True, report


def patch_fishing_points(path):
    src = open(path, encoding='utf-8', errors='strict').read()
    out = []
    for old, new, label in FISHING_POINTS:
        pat = re.compile(r'(\{\s*)0x%x(\s*,\s*\d+\s*,\s*\{[^}]*\}\s*,\s*"%s")' %
                         (old, re.escape(label)))
        ms = list(pat.finditer(src))
        if len(ms) != 1:
            print(f'  !! fishing point "{label}" 0x{old:x} 命中 {len(ms)} 处')
            return False, out
        src = pat.sub(lambda m: m.group(1) + ('0x%x' % new) + m.group(2), src)
        out.append((label, old, new))
    open(path, 'w', encoding='utf-8', newline='').write(src)
    return True, out


def patch_common_exit_bytes(path):
    src = open(path, encoding='utf-8', errors='strict').read()
    old = '0x48, 0x8B, 0x05, 0x53, 0xFC, 0xEF, 0x00'
    new = '0x48, 0x8B, 0x05, 0xC3, 0x25, 0xF0, 0x00'
    n = src.count(old)
    if n != 1:
        print(f'  !! expectedCommonExit 字节出现 {n} 次')
        return False
    src = src.replace(old, new)
    open(path, 'w', encoding='utf-8', newline='').write(src)
    return True


if __name__ == '__main__':
    ok_all = True
    for rel, items in MAPS.items():
        p = os.path.join(ROOT, rel)
        print(f'=== {rel} ===')
        ok, rep = patch_names(p, items)
        for name, old, new, kind in rep:
            print(f'  {name:38s} 0x{old:X} -> 0x{new:X}  [{kind}]')
        if not ok:
            ok_all = False

    p = os.path.join(ROOT, 'AutoFish/autofish.cpp')
    print('=== AutoFish g_fishingPoints ===')
    ok, rep = patch_fishing_points(p)
    for label, old, new in rep:
        print(f'  {label:22s} 0x{old:x} -> 0x{new:x}')
    ok_all &= ok

    print('=== AutoFish expectedCommonExit 字节 ===')
    ok = patch_common_exit_bytes(p)
    print('  ', 'OK' if ok else 'FAILED')
    ok_all &= ok

    print('\nRESULT:', 'ALL OK' if ok_all else 'HAS FAILURES')
