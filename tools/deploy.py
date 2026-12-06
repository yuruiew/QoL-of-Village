#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
部署新编译的 DLL 到游戏 Mods 目录（先整体备份，可一键回滚）
用法:
  python work/deploy.py            # 备份 + 部署
  python work/deploy.py --rollback <备份时间戳>
"""
import os, sys, shutil, time, hashlib, glob

GAME = r'D:/Game/Steam/steamapps/common/Village in the Shade'
OUT = r'E:/Develop/WorkBuddy/2026-12-05-23-54-00/qol/build/out'
BAK = r'E:/Develop/WorkBuddy/2026-12-05-23-54-00/qol/backup_mods'

# dll 名 -> Mods 下目录
TARGET = {
    'autofish.dll':         'AutoFish_v1.6.10',
    'autopet.dll':          'AutoPet_v0.6.14',
    'birthdayreminder.dll': 'BirthdayReminder_v1.2.1',
    'huntoneshot.dll':      'HuntOneShot_v1.1.21',
    'minehelper.dll':       'MineHelper_v1.0.22',
    'monstermark.dll':      'MonsterMark_v1.1.4',
    'saveguard.dll':        'SaveGuard_v1.3.18',
    'modmanager.dll':       'ModManager_v1.2.23',
}


def sha(p):
    return hashlib.sha256(open(p, 'rb').read()).hexdigest()[:16]


def do_backup():
    ts = time.strftime('%Y%m%d_%H%M%S')
    dest = os.path.join(BAK, ts)
    os.makedirs(dest, exist_ok=True)
    n = 0
    for dll, folder in TARGET.items():
        src = os.path.join(GAME, 'Mods', folder, dll)
        if os.path.exists(src):
            shutil.copy2(src, os.path.join(dest, dll))
            n += 1
    # 热配置一并备份
    for f in glob.glob(os.path.join(GAME, 'QoL_hot.json*')):
        shutil.copy2(f, dest)
    print(f'备份 {n} 个 DLL -> {dest}')
    return ts


def deploy():
    todo = []
    for dll, folder in TARGET.items():
        new = os.path.join(OUT, dll)
        if os.path.exists(new):
            todo.append((dll, folder, new))
    if not todo:
        print('build/out 里没有可部署的 DLL')
        return
    ts = do_backup()
    for dll, folder, new in todo:
        dst = os.path.join(GAME, 'Mods', folder, dll)
        if not os.path.isdir(os.path.dirname(dst)):
            print(f'  跳过（目录不存在）{folder}')
            continue
        old_sha = sha(dst) if os.path.exists(dst) else 'none'
        shutil.copy2(new, dst)
        print(f'  部署 {dll:<22} {old_sha} -> {sha(dst)}  ({os.path.getsize(dst)} B)')
    print(f'\n完成。回滚: python work/deploy.py --rollback {ts}')


def rollback(ts):
    src = os.path.join(BAK, ts)
    if not os.path.isdir(src):
        print('备份不存在:', src)
        return
    for dll, folder in TARGET.items():
        p = os.path.join(src, dll)
        if os.path.exists(p):
            shutil.copy2(p, os.path.join(GAME, 'Mods', folder, dll))
            print(f'  回滚 {dll}')
    print('回滚完成')


if __name__ == '__main__':
    if '--rollback' in sys.argv:
        rollback(sys.argv[sys.argv.index('--rollback') + 1])
    else:
        deploy()
