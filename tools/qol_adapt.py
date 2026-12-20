# -*- coding: utf-8 -*-
"""qol_adapt.py —— 静谧田园 QoL 套件「游戏更新适配」全流程脚本

适用场景：游戏更新 -> village.exe 变了 -> 自动把 9 个 MOD 重新定位到新 exe。

子命令（每个都可以单独跑；`all` 串起完整流程）：
  snapshot   记录当前「已适配」状态：exe 参考副本 + 源码常量/期望字节/调用点基线
  plan       读取新 exe，自动推导所有地址常量、期望字节位置、字面量；输出待人工确认清单
  apply      按 plan 改写源码（常量、HotConfig 默认值、期望字节、字面量、版本闸门/日志文案、版本号）
  verify     复刻各 MOD 的自检（期望字节 memcmp、E8 调用目标、RTTI/vtable 链）
  hot        从源码重新生成 QoL_hot.json
  build      调 build.py 编译全部/指定 MOD
  deploy     备份旧 Mods -> 部署新 DLL + modinfo.txt + QoL_hot.json 到游戏目录
  new-release  克隆上一版 release 目录为新版本（机械替换版本号/指纹/新 DLL/热配置 + 生成文档草稿）
  package    重生成文件清单.txt + 打包 zip
  all         plan -> apply -> verify -> hot -> build（可加 --deploy / --release 继续后续）

自动推导不出来（或低置信度）的项会写入 `qol/work/adapt_overrides.json` 模板；
人工把值填进去（键名与清单一致）后重跑 `apply` 即可。

依赖：Python 3、capstone（pip install capstone）。
"""
import argparse
import ast
import datetime
import hashlib
import json
import os
import re
import shutil
import struct
import subprocess
import sys
import time
import zipfile

try:
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    sys.stderr.reconfigure(encoding='utf-8', errors='replace')
except Exception:
    pass

WORK = os.path.dirname(os.path.abspath(__file__))
QOL = os.path.dirname(WORK)
ROOT = os.path.dirname(QOL)
SRC = os.path.join(QOL, 'build', 'src')
OUT = os.path.join(QOL, 'build', 'out')
STATE = os.path.join(WORK, 'adapt_state')
REFDIR = os.path.join(QOL, 'ref')
RELEASE_DIR = os.path.join(ROOT, 'release')
REPO_DIR = os.path.join(ROOT, 'repo_QoL-of-Village')
GAME_DIR_DEFAULT = r'D:/Game/Steam/steamapps/common/Village in the Shade'
EXE_DEFAULT = os.path.join(GAME_DIR_DEFAULT, 'village.exe')
BASELINE_PATH = os.path.join(STATE, 'baseline.json')
PLAN_PATH = os.path.join(STATE, 'plan_latest.json')
OVERRIDES_PATH = os.path.join(WORK, 'adapt_overrides.json')

sys.path.insert(0, WORK)
from pewin import PE  # noqa: E402

try:
    import capstone
    from capstone import x86 as cs_x86
    MD = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
    MD.detail = True
except Exception:  # pragma: no cover
    capstone = None
    MD = None
    cs_x86 = None


# ============================================================
# 需要适配的常量清单（按源文件；常量名是跨版本稳定的）
# ============================================================
TARGETS = {
    'AutoFish/autofish.cpp': [
        'RVA_FISHING_COMMON_EXIT', 'RVA_FISHING_COMMON_EXIT_CONTINUE',
        'RVA_FISHING_UPDATE_EPILOGUE', 'RVA_FISHING_SUCCESS_COMPLETION_GATE',
        'RVA_FISHING_SUCCESS_GATE_CONTINUE', 'RVA_FISHING_CANCEL_REQUEST',
        'RVA_FISHING_CANCEL_REQUEST_CONTINUE', 'RVA_FISHING_PHASE4_FINISH',
        'RVA_FISHING_PHASE4_CLEANUP', 'RVA_FISHING_PHASE4_NATIVE_CONTINUE',
        'RVA_FISHING_NATIVE_ACTION_FINISH', 'RVA_FISHING_VTABLE',
        'RVA_FISHING_GAME_ROOT_SLOT', 'RVA_FISHING_SAVE_DATA_VTABLE',
        'RVA_FISHING_MONITOR_TARGET', 'RVA_SUCCESS_EXIT_JUMP',
        'RVA_DIRECT_NULL_EXIT', 'RVA_STATE_DISPATCH', 'RVA_SUCCESS_PHASE',
        'RVA_NO_TRASH_HOOK', 'RVA_NO_TRASH_CONTINUE', 'RVA_NO_TRASH_SKIP_TARGET',
    ],
    'AutoPet/autopet.cpp': [
        'LIVESTOCK_VTABLE', 'CREATURE_VTABLE', 'COM_UNIT_LIVESTOCK_VTABLE',
        'GAME_ROOT', 'LOVE_SETTER', 'RATE_MODIFIER', 'STATUS_SETTER',
    ],
    'BirthdayReminder/birthdayreminder.cpp': [
        'RVA_CLOCK_LEA', 'RVA_NPC_SEND_PRESENT',
    ],
    'HuntOneShot/huntoneshot.cpp': [
        'RVA_VT_HUNT_LEA', 'RVA_CLOCK_LEA', 'RVA_VT_HUNT', 'RVA_GAME_ROOT',
    ],
    'MineHelper/minehelper.cpp': [
        'RVA_MINE_CMP_IMM', 'RVA_MINE_JNE1', 'RVA_MINE_JNE2', 'RVA_CLOCK_LEA',
    ],
    'Scarecrow/scarecrow.cpp': [
        'RVA_IS_PLACEMENT_GIMMICK', 'RVA_PLACEMENT_LAND_PREDICATE',
        'RVA_PLACEMENT_OBJECT_PREDICATE', 'RVA_GEOMETRY_INTERSECTION_WRAPPER',
        'RVA_CURRENT_WORLD_KEY', 'RVA_RESOLVE_GEOMETRY_STATUS',
    ],
    'MonsterMark/night_map_markers.inl': [
        'RVA_NIGHT_MAP_REDRAW', 'RVA_NIGHT_MAP_INITIALIZER_CALL',
        'RVA_NIGHT_MAP_VECTOR_READ', 'RVA_NIGHT_MAP_VECTOR_RANGE_LOAD',
        'RVA_NIGHT_MAP_TASK_VTABLE', 'RVA_NIGHT_MAP_TASK_COL',
        'RVA_NIGHT_MAP_TASK_TYPE', 'RVA_NIGHT_MAP_TASK_INITIALIZE',
        'RVA_NIGHT_MAP_STAMP_VTABLE', 'RVA_NIGHT_MAP_STAMP_COL',
        'RVA_NIGHT_MAP_STAMP_TYPE', 'RVA_NIGHT_MAP_STAMP_DESTROY',
        'RVA_NIGHT_CREATURE_VTABLE', 'RVA_NIGHT_CREATURE_COL',
        'RVA_NIGHT_CREATURE_TYPE', 'RVA_NIGHT_CREATURE_DESTROY',
        'RVA_NIGHT_CREATURE_CALLBACK_VTABLE', 'RVA_NIGHT_CREATURE_CALLBACK_COL',
        'RVA_NIGHT_CREATURE_CALLBACK_COPY', 'RVA_NIGHT_CREATURE_CALLBACK_INVOKE',
        'RVA_NIGHT_CREATURE_CALLBACK_DESTROY',
        'RVA_NIGHT_MAP_INFORMATION_VTABLE', 'RVA_NIGHT_MAP_INFORMATION_COL',
        'RVA_NIGHT_MAP_INFORMATION_TYPE', 'RVA_NIGHT_COM_MAP_VTABLE',
        'RVA_NIGHT_COM_MAP_COL', 'RVA_NIGHT_COM_MAP_TYPE',
        'RVA_NIGHT_COM_MAP_SECONDARY_10', 'RVA_NIGHT_COM_MAP_SECONDARY_20',
        'RVA_NIGHT_COM_MAP_SECONDARY_248', 'RVA_NIGHT_CREATURE_CONSTRUCTOR',
        'RVA_NIGHT_CREATURE_DATA_BIND', 'RVA_NIGHT_CREATURE_ID_ACCESS',
        'RVA_NIGHT_CREATURE_ID_FORMAT', 'RVA_NIGHT_SPATIAL_SEARCH',
        'RVA_NIGHT_RAW_VECTOR_FREE', 'RVA_NIGHT_STATUS_UNIQUE_ID_GETTER',
        'RVA_NIGHT_STATUS_POSITION_GETTER', 'RVA_NIGHT_MAP_AREA_RESOLVER',
        'RVA_NIGHT_MAP_AREA_RESOLVER_BOUNDS', 'RVA_NIGHT_LIVE_AREA_RESOLVER',
        'RVA_NIGHT_MAP_AREA_PLAYER_CHAIN', 'RVA_NIGHT_MAP_AREA_PLAYER_LIVE_CALL',
        'RVA_NIGHT_MAP_AREA_PLAYER_CALL', 'RVA_NIGHT_MAP_AREA_STATUS_CHAIN',
        'RVA_NIGHT_MAP_AREA_STATUS_LIVE_CALL', 'RVA_NIGHT_MAP_AREA_STATUS_CALL',
        'RVA_NIGHT_WORLD_TO_MAP', 'RVA_NIGHT_VECTOR_ADD',
        'RVA_NIGHT_WORLD_TO_MAP_CALL', 'RVA_NIGHT_POSITION_GETTER_CALL',
        'RVA_NIGHT_VECTOR_ADD_CALL', 'RVA_NIGHT_MAP_STAMP_POSITION_COPY',
        'RVA_NIGHT_MAP_STAMP_NATIVE_LIMIT', 'RVA_NIGHT_MAP_STAMP_ALLOCATION',
        'RVA_NIGHT_MAP_STAMP_LAYOUT_WRITES', 'RVA_NIGHT_MAP_STAMP_ATLAS_TYPE',
        'RVA_NIGHT_MAP_STAMP_SELECTION', 'RVA_NIGHT_STAMP_POSITION_READ',
        'RVA_NIGHT_STAMP_RENDER_ARGS', 'RVA_NIGHT_STAMP_RENDER_CALL',
        'RVA_NIGHT_STAMP_LOOP_ADVANCE', 'RVA_NIGHT_STAMP_RENDERER',
        'RVA_NIGHT_RENDERER_R9_OVERWRITE', 'RVA_NIGHT_ENABLED_MEMBERSHIP_PROOF',
        'RVA_NIGHT_SPATIAL_OWNER_CHAIN', 'RVA_NIGHT_SPATIAL_OWNER_LOOKUP_CALL',
        'RVA_NIGHT_SPATIAL_OWNER_LOOKUP', 'RVA_NIGHT_SPATIAL_ADMISSION_WINDOW',
        'RVA_NIGHT_SPATIAL_ADMISSION_CALL', 'RVA_NIGHT_SPATIAL_ADMISSION',
        'RVA_NIGHT_SPATIAL_INDEX_INSERT_WINDOW',
        'RVA_NIGHT_SPATIAL_INDEX_INSERT_CALL', 'RVA_NIGHT_SPATIAL_INDEX_INSERT',
        'RVA_NIGHT_MEMBERSHIP_ADMISSION_CALL', 'RVA_NIGHT_MAP_DIVISOR',
        'RVA_NIGHT_MAP_SCALE_ONE', 'RVA_NIGHT_MAP_OFFSET_X',
        'RVA_NIGHT_MAP_OFFSET_Y', 'RVA_NIGHT_PLAYER_STATUS_VTABLE',
        'RVA_NIGHT_PLAYER_STATUS_COL', 'RVA_NIGHT_PLAYER_STATUS_TYPE',
        'RVA_NIGHT_EXACT_ANCHOR_SEARCH', 'RVA_NIGHT_MAP_HASH_LOOKUP',
        'RVA_NIGHT_SAVE_DATA_PTR',
    ],
    'MonsterMark/monstermark.cpp': ['RVA_GAME_ROOT'],
    # 保持原值（禁用/诊断路径）：
    # RVA_NIGHT_GIMMICK_MGR 0x1129100 / RVA_NIGHT_STATUS_SEARCH_BY_BASE_ID 0x261a00
    # RVA_NIGHT_GAME_DB_PTR 0x1129100 / SAVE_DATA_ACCESSOR / GEAR_ACCESSOR / MAP_FIND = 0
}

# 期望字节数组的站点映射（仅非直接 base+RVA 形式的特例；其余在 MonsterMark 里自动解析）
ARRAY_SITES = {
    'AutoFish/autofish.cpp': {
        'expectedSuccessGate': ('RVA', 'RVA_FISHING_SUCCESS_COMPLETION_GATE', 0),
        'expectedCommonExit': ('RVA', 'RVA_FISHING_COMMON_EXIT', 0),
        'expectedCancelPhase': ('RVA', 'RVA_FISHING_CANCEL_REQUEST', 0),
        'expectedStateDispatch': ('RVA', 'RVA_STATE_DISPATCH', 0),
        'expectedSuccessPhase': ('RVA', 'RVA_SUCCESS_PHASE', 0),
        'expectedDirectNullExit': ('RVA', 'RVA_DIRECT_NULL_EXIT', 0),
        'expectedSuccessJump': ('RVA', 'RVA_SUCCESS_EXIT_JUMP', 0),
        'loopCommonExit': ('RVA', 'RVA_FISHING_COMMON_EXIT', 0),
        'loopSuccessGate': ('RVA', 'RVA_FISHING_SUCCESS_COMPLETION_GATE', 0),
        'loopCancelPhase': ('RVA', 'RVA_FISHING_CANCEL_REQUEST', 0),
        'postCatchOriginal': ('RVA', 'RVA_FISHING_PHASE4_FINISH', 0),
        'monitorOriginal': ('RVA', 'RVA_FISHING_MONITOR_TARGET', 0),
        'NO_TRASH_ANCHOR': ('RVA', 'RVA_NO_TRASH_HOOK', 0),
        'expected#0': ('RVA', 'RVA_FISHING_PHASE4_FINISH', 0),
        'expected#1': ('RVA', 'RVA_FISHING_MONITOR_TARGET', 0),
    },
    'Scarecrow/scarecrow.cpp': {
        'kExpectedPlacement': ('RVA', 'RVA_IS_PLACEMENT_GIMMICK', 0),
        'kExpectedLandPredicate': ('RVA', 'RVA_PLACEMENT_LAND_PREDICATE', 0),
        'kExpectedObjectPredicate': ('RVA', 'RVA_PLACEMENT_OBJECT_PREDICATE', 0),
        'kExpectedGeometryWrapper': ('RVA', 'RVA_GEOMETRY_INTERSECTION_WRAPPER', 0),
        'kExpectedCurrentWorldKey': ('RVA', 'RVA_CURRENT_WORLD_KEY', 0),
        'kExpectedResolver': ('RVA', 'RVA_RESOLVE_GEOMETRY_STATUS', 0),
    },
    'MineHelper/minehelper.cpp': {
        'kSexpCmpSeq': ('RVA', 'RVA_MINE_CMP_IMM', -3),
    },
    'MonsterMark/night_map_markers.inl': {
        'spatialExpected': ('RVA', 'RVA_NIGHT_SPATIAL_SEARCH', 0),
    },
}

# AutoFish 补丁点表 g_fishingPoints：{ rva, len, { original bytes... }, "name" }
FISH_POINT_FILE = 'AutoFish/autofish.cpp'

CONST_DECL_RE = {
    'decl': None,
}


def log(msg=''):
    print(msg, flush=True)


def sha256_bytes(b):
    return hashlib.sha256(b).hexdigest().upper()


def fingerprint(path):
    data = open(path, 'rb').read()
    head = data[:65536]
    h64 = sha256_bytes(head)
    return {
        'path': os.path.abspath(path),
        'size': len(data),
        'sha256': sha256_bytes(data),
        'head64k_sha256': h64,
        'tag': h64[:16],
    }


def load_json(path):
    with open(path, encoding='utf-8') as f:
        return json.load(f)


def save_json(path, obj):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, 'w', encoding='utf-8', newline='\n') as f:
        json.dump(obj, f, ensure_ascii=False, indent=2)
        f.write('\n')


# ============================================================
# 源码解析
# ============================================================
def read_src(rel):
    with open(os.path.join(SRC, rel), encoding='utf-8', newline='') as f:
        return f.read()


def write_src(rel, text):
    with open(os.path.join(SRC, rel), 'w', encoding='utf-8', newline='') as f:
        f.write(text)


def strip_comments_c(text):
    """去掉 // 与 /* */ 注释（保留字符串内的内容大致即可，供正则解析用）。"""
    out = []
    i, n = 0, len(text)
    in_str = None
    while i < n:
        c = text[i]
        if in_str:
            out.append(c)
            if c == '\\' and i + 1 < n:
                out.append(text[i + 1]); i += 2; continue
            if c == in_str:
                in_str = None
            i += 1
            continue
        if c in ('"', "'"):
            in_str = c; out.append(c); i += 1; continue
        if c == '/' and i + 1 < n and text[i + 1] == '/':
            j = text.find('\n', i)
            if j < 0:
                break
            out.append('\n'); i = j + 1; continue
        if c == '/' and i + 1 < n and text[i + 1] == '*':
            j = text.find('*/', i + 2)
            if j < 0:
                break
            out.append(' '); i = j + 2; continue
        out.append(c); i += 1
    return ''.join(out)


def parse_constants_from_text(rel, text):
    """返回 {name: value}，读取 TEXT 里声明的地址常量当前值。"""
    clean = strip_comments_c(text)
    out = {}
    for name in TARGETS.get(rel, []):
        pat = re.compile(
            r'\b' + re.escape(name) + r'\s*=\s*(0x[0-9A-Fa-f]+|\d+)\s*;')
        m = pat.search(clean)
        if m:
            out[name] = int(m.group(1), 0)
    return out


def parse_arrays_from_text(rel, text):
    """解析 `static const unsigned char NAME[...] = {...};` 声明。
    返回列表 [{key, base_name, occ, size_decl, bytes}]，key 形如 name 或 name#N。
    """
    pat = re.compile(
        r'static\s+const\s+unsigned\s+char\s+(\w+)\s*\[\s*([^\]]*)\]\s*=\s*\{(.*?)\}\s*;',
        re.S)
    found = []
    counts = {}
    for m in pat.finditer(text):
        name, size_decl, body = m.group(1), m.group(2).strip(), m.group(3)
        body = re.sub(r'//[^\n]*', ' ', body)
        body = re.sub(r'/\*.*?\*/', ' ', body, flags=re.S)
        vals = []
        ok = True
        for tok in body.split(','):
            tok = tok.strip()
            if not tok:
                continue
            try:
                vals.append(int(tok, 0) & 0xFF)
            except ValueError:
                ok = False
                break
        if not ok or not vals:
            continue
        occ = counts.get(name, 0)
        counts[name] = occ + 1
        found.append({
            'key': name if occ == 0 and False else f'{name}#{occ}',
            'bare': name,
            'occ': occ,
            'size_decl': size_decl,
            'bytes': vals,
            'span': (m.start(), m.end()),
        })
    # 若同名只出现一次，key 使用裸名更直观
    by_name = {}
    for a in found:
        by_name.setdefault(a['bare'], []).append(a)
    for arrs in by_name.values():
        if len(arrs) == 1:
            arrs[0]['key'] = arrs[0]['bare']
    return found


def parse_night_array_sites(text):
    """解析 MonsterMark semanticsOk 里 `memcmp(reinterpret_cast<void*>(base + EXPR), ARR, ...)` 的站点。"""
    clean = strip_comments_c(text)
    sites = {}
    pat = re.compile(
        r'memcmp\(\s*reinterpret_cast<void\*>\(\s*base\s*\+\s*([^,]+?)\)\s*,\s*(\w+)\s*,', re.S)
    for m in pat.finditer(clean):
        expr = re.sub(r'\s+', '', m.group(1))
        arr = m.group(2)
        mm = re.fullmatch(r'([A-Za-z_]\w*)(?:\+(0x[0-9A-Fa-f]+|\d+))?', expr)
        if mm:
            off = int(mm.group(2), 0) if mm.group(2) else 0
            sites[arr] = ('RVA', mm.group(1), off)
            continue
        mm = re.fullmatch(r'(0x[0-9A-Fa-f]+)', expr)
        if mm:
            sites[arr] = ('LIT', int(mm.group(1), 16))
    return sites


def parse_fish_points(text):
    """AutoFish g_fishingPoints 的 3 个补丁点 RVA。"""
    clean = strip_comments_c(text)
    m = re.search(r'g_fishingPoints\s*\[\s*\d+\s*\]\s*=\s*\{(.*?)\};', clean, re.S)
    out = []
    if not m:
        return out
    for pm in re.finditer(r'\{\s*0x([0-9A-Fa-f]+)\s*,\s*(\d+)\s*,\s*\{', m.group(1)):
        out.append(int(pm.group(1), 16))
    return out


def parse_base_literals(rel, text):
    """找源码里仍在生效的 `base + 0xHEX` 地址字面量（去掉注释后）。"""
    clean = strip_comments_c(text)
    vals = []
    for m in re.finditer(r'\bbase\s*\+\s*0x([0-9A-Fa-f]{4,})\b', clean):
        v = int(m.group(1), 16)
        if v not in vals:
            vals.append(v)
    return vals


def parse_call_checks(rel, text):
    clean = strip_comments_c(text)
    out = []
    for m in re.finditer(
            r'CodeDirectCallTargets\(\s*base\s*\+\s*(RVA_\w+)\s*,\s*base\s*\+\s*(RVA_\w+)\s*\)', clean):
        out.append((m.group(1), m.group(2)))
    return out


def parse_night_checks(rel, text):
    clean = strip_comments_c(text)
    out = []
    for m in re.finditer(
            r'NightCheckType\(\s*base\s*,\s*(RVA_\w+)\s*,\s*(RVA_\w+)\s*,\s*(RVA_\w+)\s*,\s*"([^"]+)"\s*\)', clean):
        out.append((m.group(1), m.group(2), m.group(3), m.group(4)))
    return out


def release_mod_versions():
    """从最新 release 目录读取当前各 MOD 版本（文件夹名 Name_vX）。"""
    vers = {}
    if not os.path.isdir(RELEASE_DIR):
        return vers
    cands = sorted(d for d in os.listdir(RELEASE_DIR)
                   if d.startswith('VillageQoL_') and os.path.isdir(os.path.join(RELEASE_DIR, d)))
    for name in reversed(cands):
        mdir = os.path.join(RELEASE_DIR, name, 'Mods')
        if not os.path.isdir(mdir):
            continue
        for d in os.listdir(mdir):
            mm = re.match(r'^(.+?)_(v\d+\.\d+\.\d+)$', d)
            if mm:
                vers[mm.group(1)] = mm.group(2)
        if vers:
            break
    return vers


def latest_release_dir():
    if not os.path.isdir(RELEASE_DIR):
        return None
    cands = sorted(d for d in os.listdir(RELEASE_DIR)
                   if d.startswith('VillageQoL_') and os.path.isdir(os.path.join(RELEASE_DIR, d)))
    return os.path.join(RELEASE_DIR, cands[-1]) if cands else None


# ============================================================
# 期望字节数组基线（key、站点）
# ============================================================
def collect_arrays():
    arrays = []
    for rel in ('AutoFish/autofish.cpp', 'Scarecrow/scarecrow.cpp',
                'MineHelper/minehelper.cpp', 'MonsterMark/night_map_markers.inl'):
        text = read_src(rel)
        parsed = parse_arrays_from_text(rel, text)
        sites = {}
        if rel == 'MonsterMark/night_map_markers.inl':
            sites.update(parse_night_array_sites(text))
        sites.update(ARRAY_SITES.get(rel, {}))
        for arr in parsed:
            key = arr['key']
            site = sites.get(key) or sites.get(arr['bare'])
            if not site:
                continue
            arrays.append({
                'file': rel,
                'key': key,
                'bare': arr['bare'],
                'occ': arr['occ'],
                'size': len(arr['bytes']),
                'site': site,
            })
    return arrays


def site_from_desc(desc, consts, literals=None):
    """把 baseline/plan 的 site 描述换算成 RVA。"""
    if desc[0] == 'RVA':
        name, off = desc[1], desc[2]
        base = consts.get(name)
        if base is None:
            return None
        return base + off
    if desc[0] == 'LIT':
        return desc[1]
    return None


# ============================================================
# PE 镜像 + RTTI 索引 + 指令签名
# ============================================================
class Image:
    def __init__(self, path):
        self.path = path
        self.pe = PE(path)
        self.raw = self.pe.raw
        self.IB = self.pe.base
        self.rtti = RttiIndex(self)
        self._refs_cache = {}

    def in_image(self, rva):
        for nm, va, vsz, ra, rsz in self.pe.secs:
            if va <= rva < va + max(vsz, rsz):
                return nm
        return None

    def cstring_at(self, rva, maxlen=64):
        o = self.pe.r2o(rva)
        if o is None:
            return None
        e = self.raw.find(b'\0', o, o + maxlen)
        if e < 0:
            return None
        seg = self.raw[o:e]
        if len(seg) < 4 or any(b < 0x20 or b > 0x7e for b in seg):
            return None
        return seg.decode('ascii')

    def section_blobs(self, names=None):
        for nm, va, vsz, ra, rsz in self.pe.secs:
            if names is not None and nm not in names:
                continue
            if rsz:
                yield nm, va, self.raw[ra:ra + rsz]


class RttiIndex:
    """从 PE 里建立 TD / COL / vtable 的结构化索引。"""

    def __init__(self, img):
        self.img = img
        pe = img.pe
        raw = img.raw
        self.td_by_name = {}
        self.td_name = {}
        for token in (b'.?AV', b'.?AU'):
            i = 0
            while True:
                i = raw.find(token, i)
                if i < 0:
                    break
                r = pe.o2r(i)
                i += len(token)
                if r is None or r < 0x10:
                    continue
                end = raw.find(b'\0', i, i + 400)
                if end < 0:
                    continue
                try:
                    s = raw[i:end].decode('latin1')
                except Exception:
                    continue
                if '@@' not in s:
                    continue
                td = r - 0x10
                # 避免把函数名/其它串误判：要求 TD 地址 8 字节对齐且前 8 字节为 0 或可读
                if td % 8 != 0:
                    continue
                if td not in self.td_name:
                    self.td_name[td] = s
                    self.td_by_name.setdefault(s, []).append(td)

        self.cols = {}
        self.cols_by_key = {}
        for nm in ('.rdata', '.data'):
            for sec, va, blob in img.section_blobs((nm,)):
                for off in range(0, len(blob) - 0x18, 8):
                    if blob[off:off + 4] != b'\x01\x00\x00\x00':
                        continue
                    td = struct.unpack_from('<I', blob, off + 0xC)[0]
                    if td not in self.td_name:
                        continue
                    col = va + off
                    mdisp = struct.unpack_from('<i', blob, off + 4)[0]
                    pdisp = struct.unpack_from('<i', blob, off + 8)[0]
                    name = self.td_name[td]
                    info = {'name': name, 'mdisp': mdisp, 'pdisp': pdisp, 'td': td}
                    self.cols[col] = info
                    self.cols_by_key.setdefault((name, mdisp, pdisp), []).append(col)
        self.vt_by_col = {}
        self.vt_col = {}
        col_set = set(self.cols)
        text_lo, text_hi = 0x1000, None
        for nm, va, vsz, ra, rsz in pe.secs:
            if nm == '.text':
                text_lo, text_hi = va, va + max(vsz, rsz)
        for nm in ('.rdata', '.data'):
            for sec, va, blob in img.section_blobs((nm,)):
                for off in range(0, len(blob) - 8, 8):
                    v = struct.unpack_from('<Q', blob, off)[0]
                    c = v - img.IB
                    if c not in col_set:
                        continue
                    pos = va + off
                    vt = pos + 8
                    s0 = pe.u64(vt)
                    if s0 is None:
                        continue
                    s0r = s0 - img.IB
                    if s0 != 0 and not (text_lo <= s0r < (text_hi or 0x2000000)):
                        continue
                    if vt not in self.vt_col:
                        self.vt_col[vt] = c
                        self.vt_by_col.setdefault(c, []).append(vt)
        for c in self.vt_by_col:
            self.vt_by_col[c] = sorted(set(self.vt_by_col[c]))


def classify_rva(img, rva):
    ri = img.rtti
    if rva in ri.vt_col:
        col = ri.vt_col[rva]
        info = ri.cols[col]
        lst = ri.vt_by_col[col]
        return {'kind': 'vtable', 'col': col, 'class': info['name'],
                'mdisp': info['mdisp'], 'pdisp': info['pdisp'],
                'ordinal': lst.index(rva), 'ncols': len(lst)}
    if rva in ri.cols:
        info = ri.cols[rva]
        return {'kind': 'col', 'class': info['name'],
                'mdisp': info['mdisp'], 'pdisp': info['pdisp']}
    if rva in ri.td_name:
        return {'kind': 'type', 'class': ri.td_name[rva]}
    sec = img.in_image(rva)
    s = img.cstring_at(rva)
    if s and len(s) >= 4:
        return {'kind': 'string', 'text': s, 'section': sec}
    if sec == '.text':
        return {'kind': 'code', 'section': sec}
    return {'kind': 'data', 'section': sec}


def build_code_pattern(img, rva, min_bytes=26, max_ins=8):
    """从 rva 起反汇编若干条指令，生成带通配的字节模板 [(byte, is_mask)]。
    掩码：RIP 相对内存位移、相对跳转/调用立即数、绝对虚拟地址立即数。
    """
    if MD is None:
        return None
    raw = img.pe.rd(rva, 96)
    if len(raw) < 4:
        return None
    patt = []
    total = 0
    n = 0
    for ins in MD.disasm(raw, img.IB + rva):
        if n >= max_ins:
            break
        bs = bytes(ins.bytes)
        if not bs:
            break
        mask = [False] * len(bs)
        doff = getattr(ins, 'disp_offset', 0)
        dsz = getattr(ins, 'disp_size', 0)
        ioff = getattr(ins, 'imm_offset', 0)
        isz = getattr(ins, 'imm_size', 0)
        rip_rel = False
        imm_rel = False
        imm_abs = False
        for op in ins.operands:
            if op.type == cs_x86.X86_OP_MEM and op.mem.base == cs_x86.X86_REG_RIP:
                rip_rel = True
            if op.type == cs_x86.X86_OP_IMM:
                if ins.group(capstone.CS_GRP_JUMP) or ins.group(capstone.CS_GRP_CALL):
                    imm_rel = True
                else:
                    val = op.imm
                    if img.IB <= val < img.IB + 0x2000000:
                        imm_abs = True
        if rip_rel and dsz:
            for k in range(doff, min(len(bs), doff + dsz)):
                mask[k] = True
        if (imm_rel or imm_abs) and isz:
            for k in range(ioff, min(len(bs), ioff + isz)):
                mask[k] = True
        patt.extend((b, mask[i]) for i, b in enumerate(bs))
        total += len(bs)
        n += 1
        if total >= min_bytes and sum(1 for _, m in patt if not m) >= 10:
            break
    unmasked = sum(1 for _, m in patt if not m)
    if len(patt) < 4 or unmasked < 4:
        return None
    return patt


def search_pattern(img, patt, sections=('.text',), limit=64):
    """在指定段里搜索带通配的字节模板，返回 RVA 列表。"""
    if not patt:
        return []
    parts = []
    for b, m in patt:
        parts.append(b'.' if m else re.escape(bytes([b])))
    rx = re.compile(b''.join(parts), re.S)
    hits = []
    for nm, va, blob in img.section_blobs(sections):
        for mm in rx.finditer(blob):
            hits.append(va + mm.start())
            if len(hits) >= limit:
                return hits
    return hits


def decode_rip_target(img, ins_rva):
    """若 ins_rva 处第一条指令带 RIP 相对内存操作数，返回其目标 RVA。"""
    if MD is None:
        return None
    raw = img.pe.rd(ins_rva, 16)
    for ins in MD.disasm(raw, img.IB + ins_rva):
        for op in ins.operands:
            if op.type == cs_x86.X86_OP_MEM and op.mem.base == cs_x86.X86_REG_RIP:
                return ins_rva + ins.size + op.mem.disp
        return None
    return None


def find_ref_sites(img, target_rva):
    """找 .text 里引用 target_rva 的 RIP 相对指令起点（只覆盖常见 modrm rm=101 指令）。"""
    cache = img._refs_cache
    if not cache:
        want_cache = {}
        va, blob = img.pe.text_bytes()
        modrm_rx = re.compile(rb'[\x05\x0d\x15\x1d\x25\x2d\x35\x3d]')
        # 第一遍：用常见指令形态收集所有引用，缓存按目标归类
        for m in modrm_rx.finditer(blob):
            p = m.start()
            if p + 5 > len(blob):
                break
            disp = struct.unpack_from('<i', blob, p + 1)[0]
            naive_target = va + p + 5 + disp
            # 仅保留目标落在镜像内、像被引用的地址（缓存大量目标会慢；这里只验证指令形态）
            # 用 capstone 验证 p 确实是某条 RIP 相对指令的 modrm 位置
            for s in range(max(0, p - 4), p + 1):
                chunk = blob[s:p + 5]
                try:
                    insns = list(MD.disasm(chunk, img.IB + va + s))
                except Exception:
                    insns = []
                if not insns:
                    continue
                ins = insns[0]
                if s + ins.size != p + 5:
                    continue
                for op in ins.operands:
                    if op.type == cs_x86.X86_OP_MEM and op.mem.base == cs_x86.X86_REG_RIP:
                        tgt = va + s + ins.size + op.mem.disp
                        want_cache.setdefault(tgt, []).append(va + s)
                        break
                break
        cache.update(want_cache)
        img._refs_cache = cache
    return cache.get(target_rva, [])[:24]


def xref_candidates(old_img, new_img, old_rva, limit=12):
    """用旧 exe 里引用 old_rva 的指令做签名，在新 exe 找到对应指令并解出新目标。"""
    sites = find_ref_sites(old_img, old_rva)
    votes = {}
    for site in sites:
        patt = build_code_pattern(old_img, site, min_bytes=14)
        if not patt:
            continue
        hits = search_pattern(new_img, patt, limit=16)
        for h in hits:
            tgt = decode_rip_target(new_img, h)
            if tgt is None:
                continue
            if not (0x1000 <= tgt < 0x12000000):
                continue
            votes[tgt] = votes.get(tgt, 0) + 1
    return votes


def raw_bytes_candidates(old_img, new_img, old_rva, length=16):
    """对非代码/静态数据：直接按旧字节搜索（只搜非 text 段）。"""
    data = old_img.pe.rd(old_rva, length)
    if len(data) < 4:
        return []
    if not any(data):
        return []
    hits = []
    for nm, va, blob in new_img.section_blobs(None):
        start = 0
        while len(hits) < 32:
            j = blob.find(data, start)
            if j < 0:
                break
            hits.append(va + j)
            start = j + 1
    return hits


def string_candidates(old_img, new_img, s):
    needle = s.encode('ascii', 'ignore') + b'\0'
    hits = []
    for nm, va, blob in new_img.section_blobs(None):
        start = 0
        while len(hits) < 16:
            j = blob.find(needle, start)
            if j < 0:
                break
            hits.append(va + j)
            start = j + 1
    return hits


# ============================================================
# 解析器：把旧 RVA 推导到新 RVA
# ============================================================
def initial_resolution(old_img, new_img, old_rva, desc):
    """返回 (method, candidates, extra_conf)。候选按可能性排序。"""
    kind = desc['kind']
    if kind == 'type':
        hits = new_img.rtti.td_by_name.get(desc['class'], [])
        return 'rtti-type', list(hits), 'high' if len(hits) == 1 else 'low'
    if kind == 'col':
        key = (desc['class'], desc['mdisp'], desc['pdisp'])
        hits = new_img.rtti.cols_by_key.get(key, [])
        return 'rtti-col', list(hits), 'high' if len(hits) == 1 else 'low'
    if kind == 'vtable':
        key = (desc['class'], desc['mdisp'], desc['pdisp'])
        cols = new_img.rtti.cols_by_key.get(key, [])
        if len(cols) == 1:
            vts = new_img.rtti.vt_by_col.get(cols[0], [])
            idx = desc['ordinal']
            if idx < len(vts):
                conf = 'high' if len(vts) == desc['ncols'] else 'medium'
                return 'rtti-vtable', [vts[idx]], conf
        # 兜底：当普通代码签名
        patt = build_code_pattern(old_img, old_rva, min_bytes=18)
        hits = search_pattern(new_img, patt) if patt else []
        return 'sig-fallback', hits, 'low' if len(hits) != 1 else 'medium'
    if kind == 'string':
        hits = string_candidates(old_img, new_img, desc['text'])
        return 'string', hits, 'high' if len(hits) == 1 else 'low'

    cands = []
    method = 'masked-code' if kind == 'code' else 'raw-data'
    if kind == 'code':
        best = []
        best_mb = None
        for mb in (72, 52, 36, 22, 14):
            patt = build_code_pattern(old_img, old_rva, min_bytes=mb, max_ins=18)
            if not patt:
                continue
            hits = search_pattern(new_img, patt, sections=('.text',), limit=2048)
            if not hits:
                continue
            if len(hits) == 1:
                return f'masked-code-{mb}B', hits, 'high'
            if not best or len(hits) < len(best):
                best = hits
                best_mb = mb
            if len(best) <= 8:
                break
        cands = best
        method = f'masked-code-{best_mb}B' if best_mb else 'masked-code'
    else:
        cands = raw_bytes_candidates(old_img, new_img, old_rva, 16)
        if len(cands) > 1:
            cands2 = raw_bytes_candidates(old_img, new_img, old_rva, 24)
            if cands2:
                cands = cands2
    conf = 'high' if len(cands) == 1 else ('none' if not cands else 'low')
    return method, cands, conf


def resolve_all(old_img, new_img, targets, log_fn=None):
    """targets: list of (key, old_rva). 返回 {key: {old,new,method,confidence,status}}"""
    res = {}
    pending = []
    for key, old_rva in targets:
        desc = classify_rva(old_img, old_rva)
        method, cands, conf = initial_resolution(old_img, new_img, old_rva, desc)
        res[key] = {
            'key': key, 'old': old_rva, 'kind': desc['kind'],
            'class': desc.get('class'), 'method': method, 'confidence': conf,
            'candidates': cands, 'new': None, 'status': 'pending',
        }
        pending.append(key)

    # 第一轮：唯一命中且高置信
    for key in list(pending):
        e = res[key]
        if len(e['candidates']) == 1 and e['confidence'] in ('high',):
            e['new'] = e['candidates'][0]
            e['status'] = 'resolved'
    # 第二轮：delta 聚类 + 邻近一致性消歧（含低置信唯一候选如果通过验证）
    for _round in range(4):
        resolved = [e for e in res.values() if e['status'] == 'resolved']
        if not resolved:
            break
        deltas = {}
        for e in resolved:
            deltas.setdefault(e['new'] - e['old'], []).append(e)
        changed = False
        for key in list(pending):
            e = res[key]
            if e['status'] == 'resolved':
                continue
            cands = e['candidates']
            if not cands:
                # 尝试 xref
                votes = xref_candidates(old_img, new_img, e['old'])
                if votes:
                    ranked = sorted(votes.items(), key=lambda kv: (-kv[1], kv[0]))
                    top_v = ranked[0][1]
                    second_v = ranked[1][1] if len(ranked) > 1 else 0
                    if top_v >= 2 and top_v >= second_v * 2:
                        e['new'] = ranked[0][0]
                        e['status'] = 'resolved'
                        e['confidence'] = 'medium'
                        e['method'] = e['method'] + '+xref'
                        changed = True
                        continue
                    cands = [k for k, _ in ranked[:32]]
                    e['candidates'] = cands
                    e['method'] += '+xref'
                else:
                    # 对 data 也试一下 code 签名（例如指向的是一段函数/字节）
                    patt = build_code_pattern(old_img, e['old'], min_bytes=16)
                    hits = search_pattern(new_img, patt, limit=64) if patt else []
                    if hits:
                        cands = hits
                        e['candidates'] = hits
                        e['method'] += '+sig'
            if not cands:
                continue
            if len(cands) == 1:
                # 唯一候选但此前置信度低（如多命中→raw trim 后唯一）
                e['new'] = cands[0]
                e['status'] = 'resolved'
                if e['confidence'] == 'low':
                    e['confidence'] = 'medium'
                changed = True
                continue
            # 多候选：优先精确 delta 在已知聚类中的，再看旧空间邻近
            scored = []
            for c in cands:
                d = c - e['old']
                score = 0
                if d in deltas:
                    score += 100 + len(deltas[d])
                # 邻居：旧地址相近（<=0x40000）的已解项其 delta
                best_nb = None
                for r in resolved:
                    dist = abs(r['old'] - e['old'])
                    if dist <= 0x40000:
                        if best_nb is None or dist < best_nb[0]:
                            best_nb = (dist, r)
                if best_nb:
                    dist, r = best_nb
                    exp = e['old'] + (r['new'] - r['old'])
                    if c == exp:
                        score += 60
                    elif abs(c - exp) <= 0x20 and (r['new'] - r['old']) == d:
                        score += 50
                    elif abs(c - exp) <= 0x200:
                        score += 10
                scored.append((score, c))
            scored.sort(reverse=True)
            if scored[0][0] > 0 and (len(scored) == 1 or scored[0][0] > scored[1][0]):
                e['new'] = scored[0][1]
                e['status'] = 'resolved'
                e['confidence'] = 'medium' if scored[0][0] >= 60 else 'low'
                e['method'] += '+delta'
                changed = True
        if not changed:
            break
    # 清理状态
    for e in res.values():
        if e['status'] != 'resolved':
            e['status'] = 'unresolved'
            e['new'] = None
    return res


# ============================================================
# snapshot
# ============================================================
def cmd_snapshot(args):
    exe = args.exe or EXE_DEFAULT
    fp = fingerprint(exe)
    os.makedirs(REFDIR, exist_ok=True)
    os.makedirs(STATE, exist_ok=True)
    build = args.build
    gver = args.game_version
    # 若未提供，从已有 baseline / release 名称推断
    if (not build or not gver) and os.path.exists(BASELINE_PATH):
        try:
            ob = load_json(BASELINE_PATH)
            build = build or ob['build']
            gver = gver or ob['game_version']
        except Exception:
            pass
    if (not build or not gver):
        rel = latest_release_dir()
        if rel:
            mm = re.search(r'VillageQoL_(v[\d.]+)_build(\d+)', os.path.basename(rel))
            if mm:
                gver = gver or mm.group(1)
                build = build or mm.group(2)
    if not build:
        build = 'unknown'
    if not gver:
        gver = 'unknown'
    ref_name = f'village_{gver}_build{build}.exe'
    ref_path = os.path.join(REFDIR, ref_name)
    if not os.path.exists(ref_path) or sha256_bytes(open(ref_path, 'rb').read()) != fp['sha256']:
        shutil.copy2(exe, ref_path)
    img = Image(exe)
    constants = []
    for rel, names in TARGETS.items():
        text = read_src(rel)
        vals = parse_constants_from_text(rel, text)
        for name in names:
            if name not in vals:
                log(f'[WARN] 常量未找到: {rel}:{name}')
                continue
            constants.append({'file': rel, 'name': name, 'value': vals[name],
                              'kind': classify_rva(img, vals[name])['kind']})
    arrays = collect_arrays()
    # 校验数组当前字节与 exe 是否一致
    consts_by_file = {rel: parse_constants_from_text(rel, read_src(rel)) for rel in TARGETS}
    bad_arr = 0
    for arr in arrays:
        rel = arr['file']
        text = read_src(rel)
        parsed = parse_arrays_from_text(rel, text)
        raw_bytes = next((bytes(a['bytes']) for a in parsed if a['key'] == arr['key']), None)
        site = site_from_desc(arr['site'], consts_by_file[rel])
        act = img.pe.rd(site, arr['size']) if site is not None else b''
        arr['sha256'] = sha256_bytes(raw_bytes or b'')
        arr['site_rva'] = site
        if raw_bytes != act:
            bad_arr += 1
            log(f'[WARN] 数组与 exe 不一致: {rel}:{arr["key"]} site={site and hex(site)}')
    # 字面量（base + 0x...）
    literals = []
    for rel in ('MonsterMark/night_map_markers.inl',):
        text = read_src(rel)
        for v in parse_base_literals(rel, text):
            k = classify_rva(img, v)['kind']
            literals.append({'id': f'@lit:{rel}:0x{v:x}', 'file': rel, 'kind': 'base_literal',
                             'old': v, 'rva_kind': k})
    # AutoFish 补丁点表
    ftext = read_src(FISH_POINT_FILE)
    for i, v in enumerate(parse_fish_points(ftext)):
        literals.append({'id': f'@fish_point:{i}', 'file': FISH_POINT_FILE, 'kind': 'fish_point',
                         'index': i, 'old': v, 'rva_kind': classify_rva(img, v)['kind']})
    # 检查/调用点基线
    checks = []
    for rel in ('MonsterMark/night_map_markers.inl',):
        t = read_src(rel)
        for a, b in parse_call_checks(rel, t):
            checks.append({'type': 'call', 'file': rel, 'site': a, 'target': b})
        for vt, col, ty, cls in parse_night_checks(rel, t):
            checks.append({'type': 'rtti', 'file': rel, 'vtable': vt, 'col': col,
                           'class_rva': ty, 'class': cls})
    # 版本信息 & MOD 版本
    mod_versions = release_mod_versions()
    baseline = {
        'schema': 1,
        'created': datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
        'exe': fp,
        'ref_exe': ref_path,
        'build': build,
        'game_version': gver,
        'mod_versions': mod_versions,
        'constants_file_order': list(TARGETS.keys()),
        'constants': constants,
        'arrays': arrays,
        'literals': literals,
        'checks': checks,
    }
    save_json(BASELINE_PATH, baseline)
    log(f'[snapshot] exe size={fp["size"]:,} tag={fp["tag"]} sha256={fp["sha256"][:16]}…')
    log(f'[snapshot] ref exe -> {ref_path}')
    log(f'[snapshot] build={build} game_version={gver} mod_versions={len(mod_versions)}')
    log(f'[snapshot] constants={len(constants)} arrays={len(arrays)} (bad={bad_arr}) '
        f'literals={len(literals)} checks={len(checks)}')
    if bad_arr:
        log('[snapshot] 注意：存在与当前 exe 不一致的数组，基线仍然写入；请先核对源码。')


# ============================================================
# plan
# ============================================================
def cmd_plan(args):
    if not os.path.exists(BASELINE_PATH):
        raise SystemExit('没有 baseline.json，请先运行 snapshot')
    base = load_json(BASELINE_PATH)
    exe = args.exe or EXE_DEFAULT
    new_fp = fingerprint(exe)
    old_fp = base['exe']
    same = new_fp['sha256'] == old_fp['sha256']
    log(f'[plan] 基线: {base["game_version"]} build {base["build"]} size={old_fp["size"]:,} '
        f'tag={old_fp["tag"]}')
    log(f'[plan] 新exe: {os.path.basename(exe)} size={new_fp["size"]:,} tag={new_fp["tag"]} '
        f'sha256={new_fp["sha256"][:16]}…')
    log(f'[plan] 指纹{"相同（同版本自检/幂等）" if same else "不同（需要适配新版本）"}')

    old_img = Image(base['ref_exe'])
    new_img = Image(exe)

    # 1) 常量
    targets = [(f"{c['file']}::{c['name']}", c['value']) for c in base['constants']]
    res = resolve_all(old_img, new_img, targets)

    # 2) 数组：站点由常量解析或字面量推导
    resolved_consts = {}
    for c in base['constants']:
        k = f"{c['file']}::{c['name']}"
        resolved_consts[(c['file'], c['name'])] = res[k]['new']
    lit_map = {}
    if any(l['kind'] == 'base_literal' for l in base['literals']):
        lt = [((l['id']), l['old']) for l in base['literals'] if l['kind'] == 'base_literal']
        lt_res = resolve_all(old_img, new_img, lt)
        for l in base['literals']:
            if l['kind'] == 'base_literal':
                r = lt_res[l['id']]
                lit_map[l['id']] = r
    arrays_plan = []
    failed_arrays = []
    for arr in base['arrays']:
        site = arr['site']
        rel = arr['file']
        new_site = None
        method = ''
        if site[0] == 'RVA':
            new_base = resolved_consts.get((rel, site[1]))
            if new_base is not None:
                new_site = new_base + site[2]; method = f'rva:{site[1]}'
        elif site[0] == 'LIT':
            oldv = site[1]
            # 尝试按 base_literal 规则解析该字面量
            lid = f'@lit:{rel}:0x{oldv:x}'
            if lid in lit_map and lit_map[lid]['new'] is not None:
                new_site = lit_map[lid]['new']; method = 'literal'
            else:
                # 直接签名解析这个地址
                r = resolve_all(old_img, new_img, [('lit', oldv)])['lit']
                if r['new'] is not None:
                    new_site = r['new']; method = 'sig-literal'
        if new_site is None:
            failed_arrays.append(arr)
            arrays_plan.append({'file': rel, 'key': arr['key'], 'size': arr['size'],
                                'old_site': arr.get('site_rva'), 'new_site': None,
                                'method': 'unresolved', 'changed': True})
            continue
        old_bytes = old_img.pe.rd(arr['site_rva'], arr['size'])
        new_bytes = new_img.pe.rd(new_site, arr['size'])
        arrays_plan.append({
            'file': rel, 'key': arr['key'], 'size': arr['size'],
            'old_site': arr['site_rva'], 'new_site': new_site,
            'method': method,
            'old_sha': sha256_bytes(old_bytes), 'new_sha': sha256_bytes(new_bytes),
            'changed': old_bytes != new_bytes,
            'new_bytes': new_bytes.hex(),
        })

    # 3) AutoFish 补丁点
    fish_res = resolve_all(
        old_img, new_img,
        [(l['id'], l['old']) for l in base['literals'] if l['kind'] == 'fish_point'])
    literals_plan = []
    for l in base['literals']:
        lid = l['id']
        if l['kind'] == 'base_literal':
            r = lit_map[lid]
        else:
            r = fish_res[lid]
        literals_plan.append({
            'id': lid, 'file': l['file'], 'kind': l['kind'], 'index': l.get('index'),
            'old': l['old'], 'new': r['new'], 'method': r['method'],
            'confidence': r['confidence'], 'status': r['status'],
            'kind_of_target': l.get('rva_kind'),
        })

    # 汇总
    const_list = []
    unresolved = []
    for c in base['constants']:
        k = f"{c['file']}::{c['name']}"
        r = res[k]
        item = {'key': k, 'file': c['file'], 'name': c['name'],
                'old': r['old'], 'new': r['new'], 'kind': r['kind'],
                'class': r['class'], 'method': r['method'],
                'confidence': r['confidence'], 'status': r['status'],
                'candidates': r['candidates'][:8]}
        const_list.append(item)
        if r['status'] != 'resolved':
            unresolved.append(item)
    for lp in literals_plan:
        if lp['status'] != 'resolved' or lp['new'] is None:
            unresolved.append({'key': lp['id'], 'file': lp['file'], 'name': lp['id'],
                               'old': lp['old'], 'new': lp['new'], 'kind': lp['kind'],
                               'method': lp['method'], 'confidence': lp['confidence'],
                               'status': 'unresolved', 'candidates': []})
    for ap in arrays_plan:
        if ap['new_site'] is None:
            unresolved.append({'key': f"{ap['file']}::{ap['key']}", 'file': ap['file'],
                               'name': ap['key'], 'old': ap.get('old_site'), 'new': None,
                               'kind': 'array', 'method': ap['method'],
                               'confidence': 'none', 'status': 'unresolved', 'candidates': []})

    # 若有 plan overrides，先套用（方便人工补表后重跑 apply/plan）
    plan = {
        'schema': 1,
        'created': datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
        'baseline_exe': base['exe'],
        'old_build': base['build'],
        'old_game_version': base['game_version'],
        'new_exe': new_fp,
        'same_fingerprint': same,
        'constants': const_list,
        'arrays': arrays_plan,
        'literals': literals_plan,
        'unresolved': unresolved,
        'summary': {
            'constants': len(const_list),
            'constants_resolved': sum(1 for c in const_list if c['status'] == 'resolved'),
            'arrays': len(arrays_plan),
            'arrays_changed': sum(1 for a in arrays_plan if a['new_site'] is not None and a['changed']),
            'literals': len(literals_plan),
            'literals_resolved': sum(1 for l in literals_plan if l['status'] == 'resolved'),
            'unresolved': len(unresolved),
            'low_confidence': sum(1 for c in const_list
                                  if c['status'] == 'resolved' and c['confidence'] == 'low'),
        },
    }
    save_json(PLAN_PATH, plan)
    s = plan['summary']
    log(f"[plan] 常量 {s['constants_resolved']}/{s['constants']} 解析成功"
        f"（低置信 {s['low_confidence']}）；数组 {s['arrays']-len(failed_arrays)}/{s['arrays']} 站点确定，"
        f"内容变化 {s['arrays_changed']}；字面量 {s['literals_resolved']}/{s['literals']}；"
        f"未解决 {s['unresolved']}")
    for ap in arrays_plan:
        if ap['new_site'] is None:
            log(f"  [数组未定] {ap['file']}::{ap['key']}")
    for u in unresolved:
        cands = ' '.join(hex(x) for x in u.get('candidates', [])[:4])
        log(f"  [待确认] {u['key']} old={u['old'] and hex(u['old'])} kind={u.get('kind')} "
            f"method={u.get('method')} cands=[{cands}]")
    review = [c for c in const_list if c['status'] == 'resolved' and c['confidence'] != 'high']
    if review:
        log(f'[plan] 中/低置信 {len(review)} 项（自动推导可能歧义，建议核对 plan_latest.json 或实测确认）：')
        for c in review:
            log(f"  [复核] {c['key']} -> {c['new'] and hex(c['new'])} ({c['method']}, {c['confidence']})")
    if unresolved:
        tmpl = {}
        for u in unresolved:
            tmpl[u['key']] = None
        if not os.path.exists(OVERRIDES_PATH):
            save_json(OVERRIDES_PATH, tmpl)
            log(f'[plan] 未解决清单模板 -> {OVERRIDES_PATH}（填入十六进制/十进制值后重跑 apply）')
        else:
            try:
                cur = load_json(OVERRIDES_PATH)
                merged = dict(tmpl)
                merged.update({k: v for k, v in cur.items() if v is not None})
                save_json(OVERRIDES_PATH, merged)
            except Exception:
                save_json(OVERRIDES_PATH, tmpl)
    log(f'[plan] plan -> {PLAN_PATH}')
    return plan


# ============================================================
# apply
# ============================================================
def bump_patch_version(v):
    m = re.match(r'^(v\d+\.\d+\.)(\d+)(.*)$', v)
    if not m:
        return v
    return f'{m.group(1)}{int(m.group(2)) + 1}{m.group(3)}'


def c_array_body(bs, indent='        '):
    lines = []
    for i in range(0, len(bs), 8):
        chunk = ', '.join(f'0x{b:02X}' for b in bs[i:i + 8])
        lines.append(indent + chunk + (',' if i + 8 < len(bs) else ''))
    return '\n' + '\n'.join(lines) + '\n    '


def source_files_for_mods():
    """所有 MOD 的源码文件（跳过 _bak_ 目录）。"""
    out = []
    for dp, dn, fn in os.walk(SRC):
        dn[:] = [d for d in dn if not d.lower().startswith('_bak')]
        for f in fn:
            if f.lower().endswith(('.cpp', '.h', '.inl')):
                rel = os.path.relpath(os.path.join(dp, f), SRC).replace('\\', '/')
                out.append(rel)
    return sorted(out)


def apply_overrides_to_plan(plan, baseline, overrides):
    """把人工/自动覆盖值合入 plan（in-place）；返回未解决项列表。"""
    unresolved = []
    for c in plan['constants']:
        if c['status'] != 'resolved' or c['new'] is None:
            v = overrides.get(c['key'], overrides.get(c['name']))
            if v is not None:
                c['new'] = int(v, 0) if isinstance(v, str) else int(v)
                c['status'] = 'resolved'
                c['method'] = 'override'
                c['confidence'] = 'manual'
    for l in plan['literals']:
        if l.get('new') is None or l.get('status') != 'resolved':
            v = overrides.get(l['id'])
            if v is not None:
                l['new'] = int(v, 0) if isinstance(v, str) else int(v)
                l['status'] = 'resolved'
                l['method'] = 'override'
                l['confidence'] = 'manual'
    for a in plan['arrays']:
        if a.get('new_site') is None:
            v = overrides.get(f"{a['file']}::{a['key']}")
            if v is not None:
                a['new_site'] = int(v, 0) if isinstance(v, str) else int(v)
                a['method'] = 'override'
    for c in plan['constants']:
        if c['status'] != 'resolved' or c['new'] is None:
            unresolved.append(c)
    for l in plan['literals']:
        if l.get('status') != 'resolved' or l.get('new') is None:
            unresolved.append(l)
    for a in plan['arrays']:
        if a.get('new_site') is None:
            unresolved.append({'key': f"{a['file']}::{a['key']}", 'old': a.get('old_site'),
                               'kind': 'array', 'method': a.get('method')})
    return unresolved


def replace_expected_array_gate(text, sha_bytes, indent='        '):
    pat = re.compile(
        r'(static\s+const\s+unsigned\s+char\s+expected\s*\[\s*32\s*\]\s*=\s*\{)(.*?)(\};)', re.S)
    def rep(m):
        return m.group(1) + c_array_body(sha_bytes, indent) + m.group(3)
    return pat.sub(rep, text, count=1)


def cmd_apply(args):
    if not os.path.exists(PLAN_PATH):
        raise SystemExit('没有 plan_latest.json，请先运行 plan')
    plan = load_json(PLAN_PATH)
    base = load_json(BASELINE_PATH)
    overrides = {}
    if os.path.exists(OVERRIDES_PATH):
        try:
            overrides = load_json(OVERRIDES_PATH) or {}
        except Exception:
            overrides = {}
    unresolved = apply_overrides_to_plan(plan, base, overrides)
    if unresolved and not args.force:
        log(f'[apply] 仍有 {len(unresolved)} 项未解决，已中止（不修改任何文件）。')
        for u in unresolved:
            log(f'  [待确认] {u["key"]} old={u.get("old") and hex(u["old"])} kind={u.get("kind")}')
        if os.path.exists(OVERRIDES_PATH):
            log(f'请把值填入 {OVERRIDES_PATH} 后重跑 apply（或 plan → apply）。')
        raise SystemExit(2)

    new_fp = plan['new_exe']
    same = bool(plan.get('same_fingerprint'))
    new_build = args.build or (plan['old_build'] if same else None)
    new_gver = args.game_version or (plan['old_game_version'] if same else None)
    if not same and (not new_build or not new_gver or new_build == 'unknown' or new_gver == 'unknown'):
        raise SystemExit('[apply] 新 exe 与基线不同，必须通过 --build <build> --game-version <vX.Y> 指定新版本标识')
    if same:
        new_build = plan['old_build']
        new_gver = plan['old_game_version']
    old_build = plan['old_build']
    old_gver = plan['old_game_version']
    old_fp = base['exe']
    new_size = new_fp['size']
    new_sha = new_fp['sha256']
    new_head64 = new_fp['head64k_sha256']
    new_tag = new_fp['tag']

    base_mod_vers = dict(base.get('mod_versions') or {})
    if same:
        new_mod_vers = dict(base_mod_vers)
    elif args.no_bump:
        new_mod_vers = dict(base_mod_vers)
    else:
        new_mod_vers = {k: bump_patch_version(v) for k, v in base_mod_vers.items()}

    # 常量新值表
    new_consts = {f"{c['file']}::{c['name']}": c['new'] for c in plan['constants']}
    new_by_file = {}
    for c in plan['constants']:
        new_by_file.setdefault(c['file'], {})[c['name']] = c['new']
    dry = args.dry_run
    total_edits = 0
    changed_files = []

    for rel in list(TARGETS.keys()):
        text = read_src(rel)
        orig = text
        edits = []

        # a) 常量声明
        for name, newval in new_by_file.get(rel, {}).items():
            pat = re.compile(
                r'(\b(?:static\s+)?(?:volatile\s+)?(?:constexpr\s+)?uintptr_t\s+'
                + re.escape(name) + r'\s*=\s*)(0x[0-9A-Fa-f]+)')
            def rep(m, name=name, newval=newval):
                old = int(m.group(2), 16)
                if old == newval:
                    return m.group(0)
                edits.append(f'decl {name}: {old:#x} -> {newval:#x}')
                return m.group(1) + hex(newval)
            if not pat.search(text):
                log(f'  [WARN] 未匹配到常量声明: {rel}:{name}')
            else:
                text = pat.sub(rep, text)

        # b) HotConfig_Register 默认值
        keymap = dict(new_by_file.get(rel, {}))
        if rel == 'AutoPet/autopet.cpp':
            keymap.update({('rva_' + k): v for k, v in new_by_file.get(rel, {}).items()})
        hrx = re.compile(
            r'(HotConfig_Register\s*\(\s*"[^"]*"\s*,\s*\(void\*\)\s*&[A-Za-z0-9_:]+\s*,\s*"([A-Za-z0-9_]+)"\s*,\s*HOT_RVA\s*,\s*)(0x[0-9A-Fa-f]+)\s*\)')
        def rep_hot(m):
            key = m.group(2)
            if key not in keymap:
                return m.group(0)
            old = int(m.group(3), 16)
            nv = keymap[key]
            if old == nv:
                return m.group(0)
            edits.append(f'hot {key}: {old:#x} -> {nv:#x}')
            return m.group(1) + hex(nv) + ')'
        text = hrx.sub(rep_hot, text)

        # c) 数组字节
        for a in plan['arrays']:
            if a.get('new_site') is not None and a.get('new_bytes') is None and not dry:
                try:
                    img_new = Image(plan['new_exe']['path'])
                    a['new_bytes'] = img_new.pe.rd(a['new_site'], a['size']).hex()
                except Exception:
                    pass
        arr_items = [a for a in plan['arrays'] if a['file'] == rel and a.get('new_site') is not None
                     and a.get('new_bytes') is not None]
        if arr_items:
            parsed = parse_arrays_from_text(rel, text)
            replacements = []
            for a in arr_items:
                nb = bytes.fromhex(a['new_bytes'])
                cur = next((x for x in parsed if x['key'] == a['key']), None)
                if cur is None:
                    log(f'  [WARN] 未找到数组声明: {rel}:{a["key"]}')
                    continue
                old_b = bytes(cur['bytes'])
                if old_b == nb:
                    continue
                if len(old_b) != len(nb):
                    log(f'  [WARN] 数组长度变化跳过: {rel}:{a["key"]} {len(old_b)}->{len(nb)}')
                    continue
                s, e = cur['span']
                # 替换花括号内部
                seg = text[s:e]
                brace0 = seg.index('{')
                brace1 = seg.rindex('}')
                newseg = seg[:brace0 + 1] + c_array_body(nb) + seg[brace1:]
                replacements.append((s, e, newseg))
                edits.append(f'array {a["key"]}: {len(nb)}B updated')
            for s, e, newseg in sorted(replacements, reverse=True):
                text = text[:s] + newseg + text[e:]

        # d) 字面量
        for l in plan['literals']:
            if l['file'] != rel or l.get('new') is None:
                continue
            oldv, newv = l['old'], l['new']
            if oldv == newv:
                continue
            if l['kind'] == 'base_literal':
                rx = re.compile(r'(\bbase\s*\+\s*)0x' + format(oldv, 'x') + r'\b', re.I)
                cnt = [0]
                def rep_lit(m):
                    cnt[0] += 1
                    return m.group(1) + hex(newv)
                nt = rx.sub(rep_lit, text)
                if nt != text:
                    edits.append(f'literal base+0x{oldv:x} -> {newv:#x} ({cnt[0]}x)')
                    text = nt
            elif l['kind'] == 'fish_point':
                rx = re.compile(r'(\{\s*)0x' + format(oldv, 'x') + r'(\s*,\s*\d+\s*,\s*\{)', re.I)
                cnt = [0]
                def rep_p(m):
                    cnt[0] += 1
                    return m.group(1) + hex(newv) + m.group(2)
                nt = rx.sub(rep_p, text)
                if nt != text:
                    edits.append(f'fish_point {oldv:#x} -> {newv:#x} ({cnt[0]}x)')
                    text = nt

        # e) MonsterMark 遗留诊断回调表（恒等于真实 callback vtable）
        if rel == 'MonsterMark/night_map_markers.inl':
            cb = new_by_file.get(rel, {}).get('RVA_NIGHT_CREATURE_CALLBACK_VTABLE')
            if cb is not None:
                rx1 = re.compile(r'(NIGHT_ALL_OBJECTS_CALLBACK_VTABLE\s*=\s*)0x[0-9A-Fa-f]+')
                nt = rx1.sub(lambda m: m.group(1) + hex(cb), text)
                if nt != text:
                    edits.append(f'NIGHT_ALL_OBJECTS_CALLBACK_VTABLE -> {cb:#x}')
                    text = nt
                rx2 = re.compile(r'(static constexpr uint32_t NIGHT_DIAG_CALLBACKS\[\]\s*=\s*\{)(.*?)(\};)', re.S)
                def rep_cb(m):
                    return m.group(1) + f'\n    {cb:#x},\n' + m.group(3)
                nt = rx2.sub(rep_cb, text)
                if nt != text:
                    # 只在内容不同时记录
                    cur_vals = re.findall(r'0x[0-9A-Fa-f]+', rx2.search(text).group(2) if rx2.search(text) else '')
                    if cur_vals != [hex(cb)]:
                        edits.append(f'NIGHT_DIAG_CALLBACKS -> [{cb:#x}]')
                        text = nt

        if text != orig:
            total_edits += len(edits)
            changed_files.append(rel)
            log(f'== {rel} ({len(edits)} edits)')
            for e in edits:
                log('  ' + e)
            if not dry:
                write_src(rel, text)
        elif edits:
            total_edits += len(edits)
            log(f'== {rel} ({len(edits)} edits, 内容无变化?)')
            for e in edits:
                log('  ' + e)

    # f) 版本闸门 exe_guard.h
    eg_rel = 'QoL_Shared/exe_guard.h'
    eg_path = os.path.join(SRC, eg_rel)
    eg_orig = open(eg_path, encoding='utf-8', newline='').read()
    eg = eg_orig
    eg = re.sub(r'(kSupportedExeSize\s*=\s*)\d+ULL', lambda m: m.group(1) + f'{new_size}ULL', eg)
    eg = re.sub(r'(kSupportedExeTag\s*=\s*)0x[0-9A-Fa-f]+ULL', lambda m: m.group(1) + f'0x{new_tag}ULL', eg)
    eg = eg.replace('0x' + old_fp['tag'], '0x' + new_tag)
    for a, b in ((old_build, new_build), (old_gver, new_gver),
                 (old_fp['tag'], new_tag), (old_fp['head64k_sha256'], new_head64),
                 (f"{old_fp['size']:,}", f"{new_size:,}"), (str(old_fp['size']), str(new_size))):
        if a and b and a != b:
            eg = eg.replace(a, b)
    if eg != eg_orig:
        log('== QoL_Shared/exe_guard.h (gate updated)')
        changed_files.append(eg_rel)
        if not dry:
            open(eg_path, 'w', encoding='utf-8', newline='').write(eg)

    # g) MonsterMark / SaveGuard SHA-256 数组 & 日志/注释指纹
    sha_bytes = bytes.fromhex(new_sha)
    gate_files = ['MonsterMark/monstermark.cpp', 'SaveGuard/saveguard.cpp']
    for rel in gate_files:
        path = os.path.join(SRC, rel)
        orig = open(path, encoding='utf-8', newline='').read()
        text = orig
        # expected[32]
        before = text
        text = replace_expected_array_gate(text, sha_bytes)
        gate_edits = 1 if text != before else 0
        # 头部注释里的指纹行
        text = re.sub(r'(VerifyExeBuild[^\n]*build\s+)\d+((?:（|\()v[\d.]+(?:）|\)))',
                      lambda m: m.group(1) + new_build + f'{m.group(2)[0]}{new_gver}{m.group(2)[-1]}', text)
        text = re.sub(r'(//\s*exe size=)\d+(,\s*SHA-256=)[0-9A-Fa-f]+',
                      lambda m: m.group(1) + str(new_size) + m.group(2) + new_sha[:32], text)
        text = re.sub(r'(//\s*build\s+)\d+(\s*\()v[\d.]+(\)\s*SHA-256)',
                      lambda m: m.group(1) + new_build + m.group(2) + new_gver + m.group(3), text)
        # 文本级指纹替换（全文件：sha/tag/head64/size）
        tok_pairs = [
            (old_fp['sha256'], new_sha),
            (old_fp['sha256'][:16], new_sha[:16]),
            (old_fp['head64k_sha256'], new_head64),
            (old_fp['tag'], new_tag),
            (f"{old_fp['size']:,}", f"{new_size:,}"),
            (str(old_fp['size']), str(new_size)),
        ]
        for a, b in tok_pairs:
            if a and b and a != b and a in text:
                text = text.replace(a, b)
        # 行级版本/构建号：日志行、比较行、宏行
        lines = text.splitlines(keepends=True)
        out_lines = []
        for line in lines:
            code = line
            sensitive = ('Log(' in line or 'mod_init' in line or 'fileSize.QuadPart' in line
                         or '#define' in line or 'VerifyExeBuild' in line or 'version' in line.lower())
            if sensitive:
                if old_build != new_build and old_build in code:
                    code = code.replace(old_build, new_build)
                if old_gver != new_gver and old_gver in code:
                    code = code.replace(old_gver, new_gver)
                if old_build != new_build and old_build in code:
                    pass
            out_lines.append(code)
        text = ''.join(out_lines)
        if text != orig:
            gate_edits += 1
            changed_files.append(rel)
            log(f'== {rel} (gate/log updated)')
            if not dry:
                open(path, 'w', encoding='utf-8', newline='').write(text)

    # h) 全 MOD 的版本号 + 日志中的游戏版本/构建号
    bump_pairs = []
    if not same and not args.no_bump:
        for mod, oldv in base_mod_vers.items():
            nv = new_mod_vers[mod]
            if nv != oldv:
                bump_pairs.append((mod, oldv, nv))
    token_pairs = [(old_build, new_build), (old_gver, new_gver)]
    for rel in source_files_for_mods():
        if rel == eg_rel:
            continue
        path = os.path.join(SRC, rel)
        orig = open(path, encoding='utf-8', newline='').read()
        text = orig
        lines = text.splitlines(keepends=True)
        new_lines = []
        edits = []
        for line in lines:
            code = line
            sensitive = ('Log(' in line or 'mod_init' in line or 'VERSION' in line
                         or '#define' in line or 'loaded' in line)
            if sensitive:
                for mod, oldv, nv in bump_pairs:
                    if rel.startswith(mod + '/') and re.search(r'(?<![\d.])' + re.escape(oldv) + r'(?![\d.])', code):
                        code = re.sub(r'(?<![\d.])' + re.escape(oldv) + r'(?![\d.])', nv, code)
                        edits.append(f'{mod} version {oldv}->{nv}')
                for a, b in token_pairs:
                    if a and b and a != b and a != 'unknown' and a in code:
                        code = code.replace(a, b)
                        edits.append(f'text {a}->{b}')
            new_lines.append(code)
        nt = ''.join(new_lines)
        if nt != orig:
            total_edits += len(edits)
            changed_files.append(rel)
            log(f'== {rel} ({len(edits)} edits)')
            for e in edits:
                log('  ' + e)
            if not dry:
                open(path, 'w', encoding='utf-8', newline='').write(nt)

    plan['target_build'] = new_build
    plan['target_game_version'] = new_gver
    plan['target_mod_versions'] = new_mod_vers
    plan['applied'] = {
        'time': datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
        'dry_run': dry,
        'edits': total_edits,
        'files': sorted(set(changed_files)),
        'overrides_used': {k: v for k, v in overrides.items() if v is not None},
        'same_fingerprint': same,
    }
    if not dry:
        save_json(PLAN_PATH, plan)
    log(f'\n[apply] {"DRY-RUN " if dry else ""}完成：改动 {total_edits} 项，涉及 {len(set(changed_files))} 个文件；'
        f'目标版本 {new_gver} / build {new_build}')
    log(f'[apply] mod 版本: ' + ', '.join(f'{k}={v}' for k, v in sorted(new_mod_vers.items())))
    return plan


# ============================================================
# verify
# ============================================================
def cmd_verify(args):
    if not os.path.exists(BASELINE_PATH):
        raise SystemExit('没有 baseline.json，请先运行 snapshot')
    base = load_json(BASELINE_PATH)
    exe = args.exe or EXE_DEFAULT
    img = Image(exe)
    fp = fingerprint(exe)
    fails = 0
    passes = 0

    def chk(label, ok, extra=''):
        nonlocal fails, passes
        if ok:
            passes += 1
        else:
            fails += 1
            log(('PASS ' if ok else 'FAIL ') + label + ((' ' + extra) if extra else ''))

    # 1) 常量值当前都在镜像范围内（除基线里为 0 的排除项）
    cur_consts = {}
    for rel in TARGETS:
        vals = parse_constants_from_text(rel, read_src(rel))
        cur_consts[rel] = vals
        for name, v in vals.items():
            chk(f'const {rel}::{name}={v:#x} in image', img.in_image(v) is not None)
    # 2) 期望字节数组
    for arr in base['arrays']:
        rel = arr['file']
        text = read_src(rel)
        parsed = parse_arrays_from_text(rel, text)
        cur = next((x for x in parsed if x['key'] == arr['key']), None)
        if not cur:
            chk(f'array {rel}::{arr["key"]} declared', False)
            continue
        site = site_from_desc(arr['site'], cur_consts[rel])
        if site is None and arr['site'][0] == 'LIT':
            lits = parse_base_literals(rel, text)
            site = lits[0] if lits else None
        if site is None:
            chk(f'array {rel}::{arr["key"]} site', False)
            continue
        act = img.pe.rd(site, len(cur['bytes']))
        ok = act == bytes(cur['bytes'])
        chk(f'array {rel}::{arr["key"]} @ {site:#x} ({len(cur["bytes"])}B)', ok,
            '' if ok else f'exp={bytes(cur["bytes"]).hex()[:48]} act={act.hex()[:48]}')
    # 3) E8 调用目标检查
    mm = 'MonsterMark/night_map_markers.inl'
    mm_text = read_src(mm)
    mm_clean = strip_comments_c(mm_text)
    for m in re.finditer(r'CodeDirectCallTargets\(\s*base\s*\+\s*(RVA_\w+)\s*,\s*base\s*\+\s*(RVA_\w+)\s*\)', mm_clean):
        a = cur_consts[mm].get(m.group(1)); b = cur_consts[mm].get(m.group(2))
        if a is None or b is None:
            chk(f'call {m.group(1)}->{m.group(2)} consts', False); continue
        b5 = img.pe.rd(a, 5)
        ok = len(b5) == 5 and b5[0] == 0xE8 and a + 5 + struct.unpack('<i', b5[1:5])[0] == b
        chk(f'call {m.group(1)}({a:#x}) -> {m.group(2)}({b:#x})', ok,
            '' if ok else b5.hex())
    # 4) RTTI NightCheckType
    for m in re.finditer(r'NightCheckType\(\s*base\s*,\s*(RVA_\w+)\s*,\s*(RVA_\w+)\s*,\s*(RVA_\w+)\s*,\s*"([^"]+)"\s*\)', mm_clean):
        vt = cur_consts[mm].get(m.group(1)); col = cur_consts[mm].get(m.group(2))
        cls = m.group(4)
        if vt is None or col is None:
            chk(f'NightCheckType {m.group(1)}', False); continue
        back = img.pe.u64(vt - 8)
        td = img.pe.u32(col + 0xC)
        cname = img.pe.rd(td + 0x10, len(cls) + 1).rstrip(b'\0').decode('latin1', 'replace') if td else ''
        ok = (back is not None and back - img.IB == col and cname == cls)
        chk(f'NightCheckType {m.group(1)} vt={vt:#x} col={col:#x} {cls}', ok,
            '' if ok else f'back={back and hex(back-img.IB)} name={cname!r}')
    # 5) 回调 vtable 槽位 & id 格式串（MonsterMark 关键语义）
    cv = cur_consts[mm].get('RVA_NIGHT_CREATURE_CALLBACK_VTABLE')
    if cv:
        cc = cur_consts[mm].get('RVA_NIGHT_CREATURE_CALLBACK_COL')
        back = img.pe.u64(cv - 8)
        chk('callback col link', back is not None and back - img.IB == cc)
        for slot, key in ((0, 'RVA_NIGHT_CREATURE_CALLBACK_COPY'),
                          (2, 'RVA_NIGHT_CREATURE_CALLBACK_INVOKE'),
                          (4, 'RVA_NIGHT_CREATURE_CALLBACK_DESTROY')):
            v = img.pe.u64(cv + 8 * slot)
            chk(f'callback slot{slot} == {key}', v is not None and v - img.IB == cur_consts[mm].get(key))
        fmt_rva = cur_consts[mm].get('RVA_NIGHT_CREATURE_ID_FORMAT')
        if fmt_rva:
            s = img.pe.rd(fmt_rva, len('pop_sensor_%s') + 1)
            chk('id format "pop_sensor_%s"', s == b'pop_sensor_%s\0', repr(s))
    # 6) exe_guard + gate SHA arrays 与当前 exe 指纹一致
    eg = open(os.path.join(SRC, 'QoL_Shared/exe_guard.h'), encoding='utf-8').read()
    msize = re.search(r'kSupportedExeSize\s*=\s*(\d+)ULL', eg)
    mtag = re.search(r'kSupportedExeTag\s*=\s*(0x[0-9A-Fa-f]+)ULL', eg)
    chk('exe_guard size matches exe', msize and int(msize.group(1)) == fp['size'])
    chk('exe_guard tag matches exe', mtag and int(mtag.group(1), 16) == int(fp['tag'], 16))
    for rel in ('MonsterMark/monstermark.cpp', 'SaveGuard/saveguard.cpp'):
        t = open(os.path.join(SRC, rel), encoding='utf-8').read()
        m = re.search(r'static\s+const\s+unsigned\s+char\s+expected\s*\[\s*32\s*\]\s*=\s*\{(.*?)\};', t, re.S)
        if m:
            b = bytes(int(x, 16) for x in re.findall(r'0x([0-9A-Fa-f]{1,2})', m.group(1)))
            chk(f'{rel} expected[32] == sha256', b.hex().upper() == fp['sha256'], '' if b.hex().upper() == fp['sha256'] else b.hex().upper()[:32])
        else:
            chk(f'{rel} expected[32] found', False)
    log(f'\n[verify] PASS={passes} FAIL={fails}')
    return 0 if fails == 0 else 1


# ============================================================
# hot / build
# ============================================================
HOT_FILES = [
    'AutoFish/autofish.cpp', 'AutoPet/autopet.cpp',
    'BirthdayReminder/birthdayreminder.cpp', 'HuntOneShot/huntoneshot.cpp',
    'MineHelper/minehelper.cpp', 'MonsterMark/monstermark.cpp',
    'MonsterMark/night_map_markers.inl', 'Scarecrow/scarecrow.cpp',
]


def generate_hot():
    pat = re.compile(
        r'HotConfig_Register\(\s*"([^"]+)"\s*,\s*\(void\*\)\s*&[\w:]+\s*,\s*"([^"]+)"\s*,\s*(HOT_RVA|HOT_INT|HOT_FLOAT)\s*,\s*([^)]+?)\s*\)')
    out = {}
    for rel in HOT_FILES:
        text = read_src(rel)
        for m in pat.finditer(text):
            mod, key, typ, val = m.group(1), m.group(2), m.group(3), m.group(4).strip()
            try:
                v = int(val, 0)
            except ValueError:
                continue
            if typ == 'HOT_RVA':
                out.setdefault(mod, {})[key] = hex(v)
            else:
                out.setdefault(mod, {})[key] = v
    return out


def cmd_hot(args):
    plan = load_json(PLAN_PATH) if os.path.exists(PLAN_PATH) else {}
    base = load_json(BASELINE_PATH) if os.path.exists(BASELINE_PATH) else {}
    gver = plan.get('target_game_version') or base.get('game_version') or 'current'
    out_path = args.out or os.path.join(WORK, f'hot_{gver}.json')
    data = generate_hot()
    txt = json.dumps(data, indent=2, ensure_ascii=False)
    txt = re.sub(r'"0x([0-9a-fA-F]+)"', lambda m: '"0x' + m.group(1).upper() + '"', txt)
    with open(out_path, 'w', encoding='utf-8', newline='\n') as f:
        f.write(txt + '\n')
    log(f'[hot] {gver}: {sum(len(v) for v in data.values())} keys in {len(data)} mods -> {out_path}')
    return out_path


def cmd_build(args):
    cmd = [sys.executable, os.path.join(WORK, 'build.py')] + list(args.mods or [])
    log('[build] ' + ' '.join(cmd))
    r = subprocess.run(cmd)
    if r.returncode != 0:
        raise SystemExit(r.returncode)


# ============================================================
# deploy / new-release / package
# ============================================================
MOD_DLLS = [
    ('AutoFish', 'autofish.dll'),
    ('AutoPet', 'autopet.dll'),
    ('BirthdayReminder', 'birthdayreminder.dll'),
    ('HuntOneShot', 'huntoneshot.dll'),
    ('MineHelper', 'minehelper.dll'),
    ('ModManager', 'modmanager.dll'),
    ('MonsterMark', 'monstermark.dll'),
    ('SaveGuard', 'saveguard.dll'),
    ('Scarecrow', 'scarecrow.dll'),
]


def modinfo_text(name, ver, size, tag, build, gver, deployed):
    return (f'# QoL MOD 版本清单（devkit deploy 生成，勿手改）\n'
            f'name={name}\nversion={ver}\ngame_size={size}\n'
            f'game_tag={tag}\ngame_build={build}\ngame_version={gver}\n'
            f'deployed={deployed}\n')


def target_meta():
    """从 plan → baseline 取目标版本信息。"""
    plan = load_json(PLAN_PATH) if os.path.exists(PLAN_PATH) else {}
    base = load_json(BASELINE_PATH) if os.path.exists(BASELINE_PATH) else {}
    if not base:
        raise SystemExit('缺少 baseline.json')
    new_fp = plan.get('new_exe') or base['exe']
    return {
        'plan': plan,
        'base': base,
        'fp': new_fp,
        'build': plan.get('target_build') or base['build'],
        'gver': plan.get('target_game_version') or base['game_version'],
        'mod_versions': plan.get('target_mod_versions') or base.get('mod_versions') or {},
    }


def cmd_deploy(args):
    meta = target_meta()
    game = args.game_dir or GAME_DIR_DEFAULT
    fp = meta['fp']
    build, gver, vers = meta['build'], meta['gver'], meta['mod_versions']
    hot = args.hot or os.path.join(WORK, f'hot_{gver}.json')
    if not os.path.exists(hot):
        log(f'[deploy] 未找到热配置 {hot}，先生成热配置…')
        cmd_hot(argparse.Namespace(out=hot))
    mods_dir = os.path.join(game, 'Mods')
    ts = time.strftime('%Y%m%d_%H%M%S')
    bak = os.path.join(QOL, 'backup_mods', f'adapt_{gver}_{ts}')
    if isinstance(args.dry_run, bool) and args.dry_run:
        log(f'[deploy][dry-run] game={game} build={build} gver={gver} versions={vers}')
        return
    os.makedirs(bak, exist_ok=True)
    if os.path.isdir(mods_dir):
        shutil.copytree(mods_dir, os.path.join(bak, 'Mods'))
    for f in ('QoL_hot.json',):
        p = os.path.join(game, f)
        if os.path.exists(p):
            shutil.copy2(p, os.path.join(bak, f))
    log(f'[deploy] backup -> {bak}')
    for name, dll in MOD_DLLS:
        for d in list(os.listdir(mods_dir)) if os.path.isdir(mods_dir) else []:
            if d.startswith(name + '_') and os.path.isdir(os.path.join(mods_dir, d)):
                shutil.move(os.path.join(mods_dir, d), os.path.join(bak, 'old_' + d))
                log(f'  moved old {d}')
    deployed = time.strftime('%Y-%m-%dT%H:%M:%S')
    for name, dll in MOD_DLLS:
        ver = vers.get(name, 'v0.0.0')
        dst = os.path.join(mods_dir, f'{name}_{ver}')
        os.makedirs(dst, exist_ok=True)
        src = os.path.join(OUT, dll)
        if not os.path.exists(src):
            log(f'  [WARN] 缺少编译产物 {src}')
            continue
        shutil.copy2(src, os.path.join(dst, dll))
        with open(os.path.join(dst, 'modinfo.txt'), 'w', encoding='utf-8', newline='\n') as f:
            f.write(modinfo_text(name, ver, fp['size'], fp['tag'], build, gver, deployed))
        log(f'  deployed {name}_{ver}/{dll}')
    shutil.copy2(hot, os.path.join(game, 'QoL_hot.json'))
    log('[deploy] QoL_hot.json updated')


def _replace_doc_tokens(text, repls):
    for a, b in repls:
        if a and b and a != b and a in text:
            text = text.replace(a, b)
    return text


def cmd_new_release(args):
    meta = target_meta()
    fp = meta['fp']
    old_rel = latest_release_dir()
    if not old_rel:
        raise SystemExit('找不到上一版 release 目录')
    old_name = os.path.basename(old_rel)
    m = re.search(r'VillageQoL_(v[\d.]+)_build(\d+)', old_name)
    if not m:
        raise SystemExit(f'无法解析旧 release 目录名: {old_name}')
    old_gver, old_build = m.group(1), m.group(2)
    base = meta['base']
    gver, build, vers = meta['gver'], meta['build'], meta['mod_versions']
    new_name = f'VillageQoL_{gver}_build{build}'
    new_rel = os.path.join(RELEASE_DIR, new_name)
    if os.path.exists(new_rel):
        log(f'[new-release] 目标目录已存在，先删除: {new_rel}')
        shutil.rmtree(new_rel)
    shutil.copytree(old_rel, new_rel)
    old_zip = os.path.join(new_rel, f'VillageQoL_{old_gver}_build{old_build}.zip')
    if os.path.exists(old_zip):
        os.remove(old_zip)

    # Mods 重建
    old_mods = os.path.join(new_rel, 'Mods')
    if os.path.isdir(old_mods):
        shutil.rmtree(old_mods)
    old_vers = base.get('mod_versions') or {}
    for name, dll in MOD_DLLS:
        ver = vers.get(name, 'v0.0.0')
        dst = os.path.join(new_rel, 'Mods', f'{name}_{ver}')
        os.makedirs(dst, exist_ok=True)
        src = os.path.join(OUT, dll)
        if os.path.exists(src):
            shutil.copy2(src, os.path.join(dst, dll))
        else:
            log(f'  [WARN] 缺少 {src}')
        with open(os.path.join(dst, 'modinfo.txt'), 'w', encoding='utf-8', newline='\n') as f:
            f.write(modinfo_text(name, ver, fp['size'], fp['tag'], build, gver,
                                 time.strftime('%Y-%m-%dT%H:%M:%S')))

    # 热配置
    hot_src = os.path.join(WORK, f'hot_{gver}.json')
    if not os.path.exists(hot_src):
        cmd_hot(argparse.Namespace(out=hot_src))
    hot_dst = os.path.join(new_rel, '游戏根目录', 'QoL_hot.json')
    if os.path.isdir(os.path.dirname(hot_dst)):
        shutil.copy2(hot_src, hot_dst)

    # 版本号 token 列表
    tok = [
        (old_build, build), (old_gver, gver),
        (f"{base['exe']['size']:,}", f"{fp['size']:,}"),
        (str(base['exe']['size']), str(fp['size'])),
        (base['exe']['tag'], fp['tag']),
        (base['exe']['sha256'], fp['sha256']),
        (base['exe']['sha256'][:16], fp['sha256'][:16]),
    ]
    for mod, oldv in old_vers.items():
        tok.append((oldv, vers.get(mod, oldv)))
    # install / uninstall bat（GBK）
    for bat in ('install.bat', 'uninstall.bat'):
        p = os.path.join(new_rel, bat)
        if not os.path.exists(p):
            continue
        t = open(p, 'rb').read().decode('gbk', 'replace')
        t = _replace_doc_tokens(t, tok)
        t = re.sub(r'(set\s+"EXE_SIZE=)\d+', lambda mm: mm.group(1) + str(fp['size']), t)
        t = re.sub(r'(set\s+"EXE_TAG=)[0-9A-Fa-f]+', lambda mm: mm.group(1) + fp['tag'], t)
        open(p, 'wb').write(t.encode('gbk'))

    # 文档：机械替换 + 生成技术复盘草稿
    for doc in ('README_使用说明.md',):
        p = os.path.join(new_rel, doc)
        if os.path.exists(p):
            t = open(p, encoding='utf-8').read()
            t = _replace_doc_tokens(t, tok)
            with open(p, 'w', encoding='utf-8', newline='\n') as f:
                f.write(t)
    plan = meta['plan']
    s = plan.get('summary', {}) if plan else {}
    exe_fp = fp
    draft = f"""# 技术复盘：QoL Mod 套件适配 build {build}（{old_gver} → {gver}）

> 本文件由 `qol_adapt.py new-release` 自动生成草稿，请补充未自动覆盖的语义说明。

## 一、指纹

| 项 | {old_gver}（旧） | {gver}（新） |
|---|---|---|
| build | {old_build} | {build} |
| size | {base['exe']['size']:,} | {exe_fp['size']:,} |
| head64k SHA-256 | `{base['exe']['head64k_sha256']}` | `{exe_fp['head64k_sha256']}` |
| tag | `{base['exe']['tag']}` | `{exe_fp['tag']}` |
| 整包 SHA-256 | `{base['exe']['sha256']}` | `{exe_fp['sha256']}` |

## 二、自动重定位结果

- 常量：{s.get('constants_resolved')}/{s.get('constants')} 解析成功（低置信 {s.get('low_confidence', 0)}）
- 期望字节数组：{s.get('arrays', 0)} 个，其中内容变化 {s.get('arrays_changed', 0)} 个
- 字面量/补丁点：{s.get('literals_resolved', 0)}/{s.get('literals', 0)}
- 未解决：{s.get('unresolved', 0)}

### 方法分布

（由 `plan_latest.json` 生成，可自行统计）

## 三、人工确认 / 覆盖

{json.dumps(plan.get('applied', {}).get('overrides_used', {}), ensure_ascii=False, indent=2)}

## 四、实测记录（待填）

- [ ] 9 个 MOD 加载成功
- [ ] 各 MOD 自检日志通过
- [ ] 关键功能实测通过

## 五、工具

- `qol_adapt.py`：本套全流程适配脚本（snapshot / plan / apply / verify / hot / build / deploy / new-release / package）
"""
    # 清理旧版本的技术复盘（新版本目录只保留本版复盘）
    for f in os.listdir(new_rel):
        if re.match(r'^技术复盘_v[\d.]+适配记录\.md$', f) and f != f'技术复盘_{gver}适配记录.md':
            os.remove(os.path.join(new_rel, f))
    draft_path = os.path.join(new_rel, f'技术复盘_{gver}适配记录.md')
    open(draft_path, 'w', encoding='utf-8', newline='\n').write(draft)
    log(f'[new-release] created {new_rel}')
    log(f'[new-release] 已自动生成草稿: {os.path.basename(draft_path)}')
    log('[new-release] 仍需人工补充：README/发布说明中的功能状态与实测记录、RELEASE_NOTES、安装器回归测试')
    if not getattr(args, 'no_package', False):
        cmd_package(argparse.Namespace(release=new_name, date_note=args.date_note or '适配新版本重打',
                                       sync_repo=False))


def cmd_package(args):
    rel_path = args.release
    if not rel_path:
        rel_path = latest_release_dir()
    elif not os.path.isabs(rel_path):
        cand = os.path.join(RELEASE_DIR, rel_path)
        rel_path = cand if os.path.isdir(cand) else rel_path
    if not os.path.isdir(rel_path):
        raise SystemExit(f'找不到 release 目录: {rel_path}')
    name = os.path.basename(rel_path)
    mm = re.search(r'VillageQoL_(v[\d.]+)_build(\d+)', name)
    gver, build = (mm.group(1), mm.group(2)) if mm else ('unknown', 'unknown')
    # 从 Mods/modinfo 读取指纹
    size = tag = build2 = gver2 = None
    mods_dir = os.path.join(rel_path, 'Mods')
    if os.path.isdir(mods_dir):
        for d in os.listdir(mods_dir):
            mi = os.path.join(mods_dir, d, 'modinfo.txt')
            if os.path.exists(mi):
                t = open(mi, encoding='utf-8').read()
                md = dict(re.findall(r'^(\w+)=(.*)$', t, re.M))
                size = int(md.get('game_size', 0)) or size
                tag = md.get('game_tag') or tag
                build2 = md.get('game_build') or build2
                gver2 = md.get('game_version') or gver2
                break
    if build2:
        build = build2
    if gver2:
        gver = gver2
    # 从 baseline / plan 拿完整指纹
    base = load_json(BASELINE_PATH) if os.path.exists(BASELINE_PATH) else {}
    plan = load_json(PLAN_PATH) if os.path.exists(PLAN_PATH) else {}
    fp = plan.get('new_exe') or base.get('exe') or {}
    if not size:
        size = fp.get('size', 0)
    sha = fp.get('sha256', '')
    date_note = args.date_note or datetime.datetime.now().strftime('%Y-%m-%d')
    rows = []
    for dp, dn, fn in os.walk(rel_path):
        dn.sort()
        for f in fn:
            if f == '文件清单.txt':
                continue
            full = os.path.join(dp, f)
            rel = os.path.relpath(full, rel_path).replace('\\', '/')
            data = open(full, 'rb').read()
            rows.append((rel, len(data), sha256_bytes(data)))
    rows.sort(key=lambda r: r[0])
    lines = []
    lines.append(f'静谧田园 QoL Mod 套件 {gver} 文件清单')
    lines.append(f'适用：build {build} / village.exe {size:,} 字节')
    lines.append(f'village.exe SHA-256：{sha}')
    lines.append(f'生成时间：{date_note}')
    lines.append('=' * 96)
    lines.append('')
    lines.append(f'{"文件":<56}{"字节":>9}  SHA-256')
    lines.append('-' * 96)
    total = 0
    for rel, sz, h in rows:
        total += sz
        lines.append(f'{rel:<56}{sz:>9}  {h}')
    lines.append('-' * 96)
    lines.append(f'共 {len(rows)} 个文件，合计 {total:,} 字节')
    lines.append('')
    lines.append('说明：')
    lines.append('  install.bat          = 一键安装（自动定位游戏目录 / 备份原版 / 旧版让位 / 复制 / 校验）')
    lines.append('  uninstall.bat        = 一键卸载（还原原版 steam_api64.dll，可选彻底清理）')
    lines.append('  steam_api64.dll      = Mod 加载器（178,176 字节）')
    lines.append('  steam_api64_org.dll  = Valve 原版备份（317,080 字节），卸载时用它还原')
    lines.append('  _qol_check.ps1       = 安装器辅助：读取 village.exe 头 64KB 的 SHA-256 前 8 字节（tag）做版本校验')
    lines.append(f'  QoL_hot.json         = {gver} 地址热配置（全量键值；必须与 DLL 同版）')
    lines.append('  其余 .dll            = 各功能 Mod，放在 Mods\\<名称>\\ 下')
    lines.append('')
    lines.append('注意：Mods\\ 下的 *.bak_* 文件不属于发布内容；本清单只列正式交付文件。')
    out_txt = '\n'.join(lines)
    with open(os.path.join(rel_path, '文件清单.txt'), 'w', encoding='utf-8', newline='\r\n') as f:
        f.write(out_txt)
    dst = rel_path + '.zip'
    files = []
    for dp, dn, fn in os.walk(rel_path):
        dn.sort()
        for f in fn:
            full = os.path.join(dp, f)
            arc = os.path.relpath(full, RELEASE_DIR).replace('\\', '/')
            files.append((full, arc))
    files.sort(key=lambda x: x[1])
    if os.path.exists(dst):
        os.remove(dst)
    with zipfile.ZipFile(dst, 'w', zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for full, arc in files:
            z.write(full, arc)
    data = open(dst, 'rb').read()
    log(f'[package] manifest {len(rows)} files / {total:,} bytes; zip {len(files)} files / {len(data):,} bytes')
    log(f'[package] ZIP SHA-256 {sha256_bytes(data)}')
    if getattr(args, 'sync_repo', False):
        sync_repo(rel_path, dst, gver, build)
    return dst


def sync_repo(rel_path, zip_path, gver, build):
    if not os.path.isdir(REPO_DIR):
        log('[sync-repo] 仓库目录不存在，跳过')
        return
    # Mods + bat + ps1 + 游戏根目录配置
    dst_mods = os.path.join(REPO_DIR, 'Mods')
    if os.path.isdir(dst_mods):
        shutil.rmtree(dst_mods)
    shutil.copytree(os.path.join(rel_path, 'Mods'), dst_mods)
    for f in ('install.bat', 'uninstall.bat', '_qol_check.ps1'):
        p = os.path.join(rel_path, f)
        if os.path.exists(p):
            shutil.copy2(p, os.path.join(REPO_DIR, f))
    h = os.path.join(rel_path, '游戏根目录', 'QoL_hot.json')
    if os.path.exists(h):
        dsth = os.path.join(REPO_DIR, '游戏根目录', 'QoL_hot.json')
        os.makedirs(os.path.dirname(dsth), exist_ok=True)
        shutil.copy2(h, dsth)
    docs = os.path.join(REPO_DIR, 'docs')
    os.makedirs(docs, exist_ok=True)
    for f in ('README_使用说明.md', '文件清单.txt', f'技术复盘_{gver}适配记录.md'):
        p = os.path.join(rel_path, f)
        if os.path.exists(p):
            shutil.copy2(p, os.path.join(docs, f))
    rels = os.path.join(REPO_DIR, 'releases')
    if os.path.isdir(rels):
        for f in os.listdir(rels):
            os.remove(os.path.join(rels, f))
        os.makedirs(rels, exist_ok=True)
        shutil.copy2(zip_path, os.path.join(rels, os.path.basename(zip_path)))
    for f in ('qol_adapt.py', 'pewin.py', 'build.py'):
        p = os.path.join(WORK, f)
        if os.path.exists(p):
            dst = os.path.join(REPO_DIR, 'tools', f)
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            shutil.copy2(p, dst)
    log('[sync-repo] Mods/docs/releases/tools synced (README_使用说明/发布说明仍需人工同步)')


def cmd_all(args):
    if args.exe or not os.path.exists(BASELINE_PATH):
        cmd_plan(args)
    else:
        cmd_plan(args)
    cmd_apply(argparse.Namespace(dry_run=False, build=args.build, game_version=args.game_version,
                                 no_bump=False, force=args.force))
    rc = cmd_verify(argparse.Namespace(exe=args.exe if hasattr(args, 'exe') else None))
    if rc != 0 and not args.force:
        raise SystemExit('[all] verify 未通过，已停止（如需继续加 --force）')
    cmd_hot(argparse.Namespace(out=None))
    cmd_build(argparse.Namespace(mods=None))
    if args.deploy:
        cmd_deploy(argparse.Namespace(dry_run=False, game_dir=None, hot=None))
    if args.new_release:
        cmd_new_release(argparse.Namespace(date_note=None, no_package=False))
    elif args.package:
        cmd_package(argparse.Namespace(release=None, date_note=None, sync_repo=False))
    log('[all] 完成')


# ============================================================
# CLI
# ============================================================
def build_parser():
    ap = argparse.ArgumentParser(description='静谧田园 QoL 套件游戏版本适配全流程脚本')
    sub = ap.add_subparsers(dest='cmd')

    p = sub.add_parser('snapshot', help='记录当前已适配 exe + 源码基线')
    p.add_argument('--exe', default=None)
    p.add_argument('--build', default=None)
    p.add_argument('--game-version', default=None)
    p.set_defaults(func=cmd_snapshot)

    p = sub.add_parser('plan', help='对新 exe 推导所有地址')
    p.add_argument('--exe', default=None)
    p.set_defaults(func=cmd_plan)

    p = sub.add_parser('apply', help='把 plan 应用到源码（默认写入；--dry-run 只预览）')
    p.add_argument('--build', default=None, help='新 build 号（如 27130486）')
    p.add_argument('--game-version', default=None, help='新游戏版本（如 v1.34）')
    p.add_argument('--dry-run', action='store_true')
    p.add_argument('--no-bump', action='store_true', help='不自动递增各 MOD 版本号')
    p.add_argument('--force', action='store_true', help='有未解决项也继续（危险）')
    p.set_defaults(func=cmd_apply)

    p = sub.add_parser('verify', help='按当前源码 + exe 复刻各 MOD 自检')
    p.add_argument('--exe', default=None)
    p.set_defaults(func=cmd_verify)

    p = sub.add_parser('hot', help='从源码重生成 QoL_hot.json')
    p.add_argument('--out', default=None)
    p.set_defaults(func=cmd_hot)

    p = sub.add_parser('build', help='编译 MOD（可指定名字，默认全部）')
    p.add_argument('mods', nargs='*')
    p.set_defaults(func=cmd_build)

    p = sub.add_parser('deploy', help='部署到游戏目录（先备份旧 Mods）')
    p.add_argument('--game-dir', default=None)
    p.add_argument('--hot', default=None)
    p.add_argument('--dry-run', action='store_true')
    p.set_defaults(func=cmd_deploy)

    p = sub.add_parser('new-release', help='克隆上一版 release 目录为新版本并生成文档草稿')
    p.add_argument('--date-note', default=None)
    p.add_argument('--no-package', action='store_true')
    p.set_defaults(func=cmd_new_release)

    p = sub.add_parser('package', help='重生成文件清单并打 zip')
    p.add_argument('--release', default=None)
    p.add_argument('--date-note', default=None)
    p.add_argument('--sync-repo', action='store_true')
    p.set_defaults(func=cmd_package)

    p = sub.add_parser('all', help='plan -> apply -> verify -> hot -> build（可选 --deploy / --package / --new-release）')
    p.add_argument('--exe', default=None)
    p.add_argument('--build', default=None)
    p.add_argument('--game-version', default=None)
    p.add_argument('--deploy', action='store_true')
    p.add_argument('--package', action='store_true')
    p.add_argument('--new-release', action='store_true')
    p.add_argument('--force', action='store_true')
    p.set_defaults(func=cmd_all)

    return ap


def main(argv=None):
    ap = build_parser()
    args = ap.parse_args(argv)
    if not getattr(args, 'cmd', None):
        ap.print_help()
        return 0
    r = args.func(args)
    if isinstance(r, int):
        return r
    return 0


if __name__ == '__main__':
    sys.exit(main())
