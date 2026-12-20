# tools —— 构建与地址重定位脚本

Python 3.8+；`qol_adapt.py` 需要 `capstone`（`pip install capstone`），其余旧脚本无第三方依赖（`sc_scan.py` 可选装 capstone）。

## 全流程适配（推荐）

| 脚本 | 用途 |
|---|---|
| `qol_adapt.py` | 游戏更新适配一条龙：`snapshot`（存基线与参考 exe）→ `plan`（自动重定位/输出待确认清单）→ `apply`（改源码/闸门/版本号）→ `verify`（复刻自检）→ `hot` → `build` → `deploy` → `new-release`（克隆发布目录+文档草稿）→ `package`。也提供 `all` 串联 |

```bash
python qol/work/qol_adapt.py plan --exe "<新 village.exe>"
python qol/work/qol_adapt.py apply --build <新build> --game-version vX.Y --dry-run
python qol/work/qol_adapt.py apply --build <新build> --game-version vX.Y
python qol/work/qol_adapt.py verify
python qol/work/qol_adapt.py hot && python qol/work/qol_adapt.py build
python qol/work/qol_adapt.py deploy
python qol/work/qol_adapt.py new-release --date-note "适配新版本"
```

完整用法、自动推导原理、人工补表（`adapt_overrides.json`）与局限见 `docs/qol_adapt_适配脚本说明.md`。
（旧的手工脚本 `adapt_133.py` / `gen_hot_133.py` / `deploy_133.py` / `finalize_133.py` / `verify_mm_133.py` 保留作为 v1.33 历史记录，新版本适配直接用 `qol_adapt.py`。）

## 构建 / 部署

| 脚本 | 用途 |
|---|---|
| `build.py` | 直接调 `cl.exe` 编译（不依赖 msbuild、不写注册表）。顶部 `TC` 指向 MSVC + SDK 解包目录 |
| `extract_vs.py` | 解包 VS 引导器 / NuGet 包，铺出可用的 MSVC 工具链 |
| `deploy.py` | 备份 → 部署到游戏 `Mods\` → 打印回滚命令 |
| `gen_hot.py` | 生成 `QoL_hot.json` 地址热配置 |
| `gen_manifest.py` | 生成发布包 `文件清单.txt`（逐文件 SHA-256） |
| `repack.py` | 按固定结构重新打包发布 zip |

```bash
python tools/build.py              # 编译全部 MOD
python tools/build.py Scarecrow    # 只编一个
python tools/deploy.py             # 备份 + 部署
python tools/deploy.py --rollback 20261206_195144
```

## 地址重定位 / 门禁复刻

MOD 里的 `semanticsOk` 是编译期门禁：地址错了就编译不过。但"编译 → 启动游戏 → 看日志"一轮要几分钟，试错成本太高。

做法是把门禁逻辑在 Python 里**完整复刻**一遍，编译前先跑：

| 脚本 | 用途 |
|---|---|
| `qolreloc.py` | 通用重定位：期望字节 + 位移通配扫描，输出候选地址与证据 |
| `mm_rtti.py` | RTTI 链解析：类型名 → TypeDescriptor → COL → vtable |
| `mm_gate.py` | 复刻 MonsterMark 的门禁检查项 |
| `mm_verify.py` | MonsterMark 全量校验（42 个 memcmp、12 条调用链、6 组 RTTI） |
| `sc_scan.py` | Scarecrow 地址扫描（簇偏移 + 调用点交叉验证） |
| `sc_patch.py` | 把定位结果写回 `scarecrow.cpp` 的常量表 |
| `sc_verify.py` | Scarecrow 22 项编译前门禁 |

```bash
python tools/mm_verify.py     # 79 项，全过才动手编译
python tools/sc_verify.py     # 22 项
```

## 几条硬规则

1. **差异必须落在位移字节内**：新旧字节逐字节比对，所有不同必须正好是 rel32 / disp32 的位置。非位移差异 > 0 就说明不是同一个函数。
2. **别信线性反汇编**：跳转表会让 capstone 失步、漏掉真实引用。改用字节级扫描（`48/4C 8D xx` 且 `modrm & 0xC7 == 0x05`），并且 `E8` 之外必须同时扫 `E9`（尾调用）。
3. **簇偏移只用来生成候选**：ICF（相同代码折叠）会把多个函数合并到同一地址，算出来的可能是 thunk，最终必须用 `vtable[0]` 或字节验证确认。
4. **没有字节锚点的结构体偏移不要写死**：改成运行期探测，失效能安全降级。

## 说明

这些脚本是开发期工具，路径（`SRC` / `OUT` / `GAME` / `TC`）写在各文件顶部，换机器要改。它们不属于发布包，也不会被 MOD 加载。
