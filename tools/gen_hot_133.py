# -*- coding: utf-8 -*-
"""从当前源码的 HotConfig_Register 默认值重新生成 QoL_hot.json（build 27130486 / v1.33）"""
import re, os, json, sys

SRC = r'E:/Develop/WorkBuddy/2026-12-05-23-54-00/qol/build/src'
FILES = [
    'AutoFish/autofish.cpp', 'AutoPet/autopet.cpp',
    'BirthdayReminder/birthdayreminder.cpp', 'HuntOneShot/huntoneshot.cpp',
    'MineHelper/minehelper.cpp', 'MonsterMark/monstermark.cpp',
    'MonsterMark/night_map_markers.inl', 'Scarecrow/scarecrow.cpp',
]
pat = re.compile(
    r'HotConfig_Register\(\s*"([^"]+)"\s*,\s*\(void\*\)\s*&[\w:]+\s*,\s*"([^"]+)"\s*,\s*(HOT_RVA|HOT_INT|HOT_FLOAT)\s*,\s*([^)]+?)\s*\)')
out = {}
for rel in FILES:
    t = open(os.path.join(SRC, rel), encoding='utf-8').read()
    for m in pat.finditer(t):
        mod, key, typ, val = m.group(1), m.group(2), m.group(3), m.group(4).strip()
        try:
            v = int(val, 0)
        except ValueError:
            continue
        if typ == 'HOT_RVA':
            out.setdefault(mod, {})[key] = hex(v)
        else:
            out.setdefault(mod, {})[key] = v
for mod in out:
    print(mod, len(out[mod]))

txt = json.dumps(out, indent=2, ensure_ascii=False)
txt = re.sub(r'"0x([0-9a-fA-F]+)"', lambda m: '"0x' + m.group(1).upper() + '"', txt)

targets = sys.argv[1:] or []
for p in targets:
    open(p, 'w', encoding='utf-8', newline='\n').write(txt + '\n')
    print('WROTE', p)
print(txt[:400])
