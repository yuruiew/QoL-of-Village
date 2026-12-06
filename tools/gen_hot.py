import re, pefile, os, json, struct

EXE = r"D:/Game/Steam/steamapps/common/Village in the Shade/village.exe"
pe = pefile.PE(EXE, fast_load=True)
raw = open(EXE, "rb").read()

def rva2off(rva):
    for s in pe.sections:
        if s.VirtualAddress <= rva < s.VirtualAddress + max(s.Misc_VirtualSize, s.SizeOfRawData):
            return s.PointerToRawData + (rva - s.VirtualAddress)
    return None

def read_rva(rva, n):
    o = rva2off(rva)
    return raw[o:o+n] if o is not None else b""

MODDIR = r"E:/Develop/WorkBuddy/2026-12-05-23-54-00/qol/src2/mods"
DELTA = 0x1AA0
TEXT_LO, TEXT_HI = 0x100000, 0xA2E687  # 代码 hook 点都 >=0x100000；字段偏移都 <0x4000，须排除

def get_hot_rvas(fn):
    src = open(os.path.join(MODDIR, fn), encoding="utf-8", errors="replace").read()
    out = []
    # HotConfig_Register("mod", (void*)&VAR, "KEY", HOT_RVA, 0xVAL)
    for m in re.finditer(r'HotConfig_Register\(\s*"([^"]+)"\s*,\s*\(void\*\)&(\w+)\s*,\s*"([^"]+)"\s*,\s*HOT_RVA\s*,\s*(0x[0-9A-Fa-f]+|\d+)', src):
        mod, var, key, val = m.group(1), m.group(2), m.group(3), m.group(4)
        v = int(val, 16) if val.startswith("0x") else int(val)
        out.append((key, v))
    return out

for fn in ["autofish.cpp"]:
    print("="*72); print(fn, "DELTA", hex(DELTA))
    rows = get_hot_rvas(fn)
    out_cfg = {}
    for key, v in rows:
        if TEXT_LO <= v < TEXT_HI:
            newv = v + DELTA
            oldb = read_rva(v, 8).hex()
            newb = read_rva(newv, 8).hex()
            out_cfg[key] = hex(newv)
            print(f"  CODE  {key:40s} {v:#08x} -> {newv:#08x}  newbytes={newb}")
        elif v < 0x10000:
            print(f"  OFF   {key:40s} {v:#08x}  (unchanged, field offset)")
        else:
            print(f"  DATA  {key:40s} {v:#08x}  (vtable/ptr: needs RTTI, NOT touched)")
    print()
    print("JSON fragment:")
    print(json.dumps({"autofish": out_cfg}, indent=2, ensure_ascii=False))
