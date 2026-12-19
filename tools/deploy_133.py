# -*- coding: utf-8 -*-
"""v1.33 (build 27130486) 部署：备份旧 Mods -> 新版本目录 + modinfo + QoL_hot.json"""
import os, shutil, time, hashlib

GAME = r'D:/Game/Steam/steamapps/common/Village in the Shade'
OUT = r'E:/Develop/WorkBuddy/2026-12-05-23-54-00/qol/build/out'
BAKROOT = r'E:/Develop/WorkBuddy/2026-12-05-23-54-00/qol/backup_mods'
HOT = r'E:/Develop/WorkBuddy/2026-12-05-23-54-00/qol/work/hot_133.json'

MODS = [
    ('AutoFish',         'autofish.dll',         'v1.6.11'),
    ('AutoPet',          'autopet.dll',          'v0.6.15'),
    ('BirthdayReminder', 'birthdayreminder.dll', 'v1.2.2'),
    ('HuntOneShot',      'huntoneshot.dll',      'v1.1.22'),
    ('MineHelper',       'minehelper.dll',       'v1.0.23'),
    ('ModManager',       'modmanager.dll',       'v1.2.27'),
    ('MonsterMark',      'monstermark.dll',      'v1.1.5'),
    ('SaveGuard',        'saveguard.dll',        'v1.3.19'),
    ('Scarecrow',        'scarecrow.dll',        'v1.0.15'),
]
GAME_SIZE = 18455560
GAME_TAG = '49CFEB9E40B03F94'
GAME_BUILD = '27130486'
GAME_VER = 'v1.33'

ts = time.strftime('%Y%m%d_%H%M%S')
bak = os.path.join(BAKROOT, 'v133_backup_' + ts)
os.makedirs(bak, exist_ok=True)
mods_dir = os.path.join(GAME, 'Mods')
if os.path.isdir(mods_dir):
    shutil.copytree(mods_dir, os.path.join(bak, 'Mods'))
for f in ('QoL_hot.json',):
    p = os.path.join(GAME, f)
    if os.path.exists(p):
        shutil.copy2(p, os.path.join(bak, f))
print('backup ->', bak)

# move old mod folders out of game Mods (they are already backed up)
for name, dll, ver in MODS:
    for d in os.listdir(mods_dir):
        if d.startswith(name + '_') and os.path.isdir(os.path.join(mods_dir, d)):
            shutil.move(os.path.join(mods_dir, d), os.path.join(bak, 'old_' + d))
            print('moved old', d)

deployed = time.strftime('%Y-%m-%dT%H:%M:%S')
for name, dll, ver in MODS:
    folder = f'{name}_{ver}'
    dst_dir = os.path.join(mods_dir, folder)
    os.makedirs(dst_dir, exist_ok=True)
    src = os.path.join(OUT, dll)
    if not os.path.exists(src):
        print('MISSING', src); continue
    shutil.copy2(src, os.path.join(dst_dir, dll))
    info = (f'# QoL MOD 版本清单（devkit deploy 生成，勿手改）\n'
            f'name={name}\nversion={ver}\ngame_size={GAME_SIZE}\n'
            f'game_tag={GAME_TAG}\ngame_build={GAME_BUILD}\ngame_version={GAME_VER}\n'
            f'deployed={deployed}\n')
    open(os.path.join(dst_dir, 'modinfo.txt'), 'w', encoding='utf-8', newline='\n').write(info)
    print('deployed', folder, dll)

shutil.copy2(HOT, os.path.join(GAME, 'QoL_hot.json'))
print('updated QoL_hot.json')
