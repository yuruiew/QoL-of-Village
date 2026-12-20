# QoL of Village — 静谧田园生活质量 MOD（v1.33 适配版）

《Village in the Shade / 静谧田园》的 QoL MOD 套件，**面向 Steam build 27130486（v1.33）重新适配**。

作者：**yuruiew**（v1.33 适配与维护）
原始 MOD 作者：**PHJ & 消失的清风**（[phjwindy/QoL_of_Village](https://github.com/phjwindy/QoL_of_Village)）、**BigL233**、**gloaming**

> ⚠️ 本仓库只适配 **build 27130486（village.exe 18,455,560 字节）**。其他版本请勿使用：地址是按该版本逐条验证定位的，装到别的版本上轻则失效、重则闪退。

## v1.33 更新（2026-12-19 首发，2026-12-20 实测修正）

游戏自动更新到 build **27130486**（v1.33）。`village.exe` 大小与上版**完全相同**（18,455,560 字节），只能靠整包 SHA-256 区分：

- 整包 SHA-256：`3896339434828D0C87F035F78856E9A1BC40206B927E67C22C097732FB4297A2`
- 头 64KB SHA-256：`49CFEB9E40B03F94C7E975C9B0144CE4047BAA5848B8D78FC9E264A30D7CBBAE`（tag `0x49CFEB9E40B03F94`）
- 9 个 MOD 全部重新定位地址并重新编译，版本号各 +1；三套版本闸门与 9 个 `modinfo.txt`（`game_tag`）同步更新。
- `QoL_hot.json` 按新地址整表重新生成（190 键），旧版热配置已失效。
- MonsterMark 顺带修正了遗留多年的失效诊断回调表（仅 F7 诊断路径）。
- 2026-12-20 进档实测：9 个 MOD 全部加载成功；修正 MonsterMark 漏改的 `offsetLoadExpected`（`InstallNightMapMarkers = OK`）、AutoPet 日志加 `readback=` 回读、SaveGuard 文案版本号（→ v1.33），重打包发布。
- 安装器加固：`install.bat` 改为校验 `village.exe` 大小 + 头 64KB SHA-256（tag），不再只看大小（v1.32 与 v1.33 大小相同，只看大小会让旧版游戏被误装）；新增 `_qol_check.ps1`。
- 详见 `docs/RELEASE_NOTES_v1.33.md` 与 `docs/技术复盘_v1.33适配记录.md`。

---

## 下载

- **二进制包**：`releases/VillageQoL_v1.33_build27130486.zip`（约 714 KB / 28 项，731,209 字节）
- **源码**：本仓库 `source/` 目录，8 个功能 MOD + `ModManager` + `QoL_Shared` 共享框架 + `PluginTemplate` 脚手架
- 包内附 `README_使用说明.md`（玩家向）、`技术复盘_v1.33适配记录.md`（开发者向）、`文件清单.txt`（逐文件 SHA-256）

## 安装（三步）

1. **装加载器**（只需一次）：关闭游戏 → 进入游戏根目录（Steam 右键 → 管理 → 浏览本地文件）→ 把原版 `steam_api64.dll`（317,080 字节）改名为 `steam_api64_org.dll` → 把包内 `steam_api64.dll`（178,176 字节）复制进去。
2. **装 MOD**：把包内 `Mods\` 下的 9 个子文件夹原样复制到游戏根目录的 `Mods\`（例如 `Mods\AutoFish_v1.6.11\autofish.dll`）。
3. **开玩**：从 Steam 启动，MOD 自动加载。首次加载成功后游戏根目录会出现 `故障日志\` 文件夹。

**懒人法**：直接双击 `install.bat`，或把游戏目录 / `village.exe` 拖到 `install.bat` 上。

> 仓库根目录本身就带 `Mods/` 和 `游戏根目录/`，所以**克隆下来直接双击 `install.bat` 就能装**，不必先解压 zip。zip 只是给不想用 git 的人准备的同一份内容。

安装器会自动完成四件事：定位游戏目录（Steam 卸载注册表 → SteamPath → 全盘常见路径 → 手动输入）→ 备份原版基座 → 同前缀旧版本移到 `待用MOD\` → 复制 MOD 并逐个核对。安装前会校验 `village.exe` 大小 + 头 64KB SHA-256（`_qol_check.ps1`，tag `49CFEB9E40B03F94`）；不符只警告并询问，不强制阻断（v1.32 与 v1.33 的 exe 大小相同，必须靠哈希区分）。

**卸载**：双击 `uninstall.bat`。可选「只还原 DLL」或「彻底清理」（`Mods` 与配置整体移到 `待用MOD_已卸载_<时间戳>\`，不直接删除）。

**手动回滚**：删掉游戏根目录的 `steam_api64.dll`，把 `steam_api64_org.dll` 改回原名即完全恢复。

> 目录里如果还有一个 `steam_api64_orig.dll`（178,176 字节），那是历史残留的**旧版加载器**，不是原版。还原时认准 317,080 字节的 `_org`。

## 热键速查

| 键 | 作用 |
|---|---|
| `F6` | 狩猎一击必杀开关（HuntOneShot，默认开启） |
| — | 其余 MOD 均为被动自动，无热键 |

键位记录在游戏根目录 `qol_hotkeys.txt`（ModManager 自动生成，可手动改，改完重启生效）。

## MOD 列表

| MOD | 版本 | 功能 | 触发 | 状态 |
|---|---|---|---|---|
| ModManager | v1.2.27 | 加载器：版本闸门、MOD 启停、`待用MOD\` 让位 | 自动 | ✅ 9/9 适配 |
| MonsterMark | v1.1.5 | 夜间地图标记幽灵老鼠 / 宝箱怪；书页与机件位置 | 开图自动 | ✅ 自检通过（`InstallNightMapMarkers = OK`），标记显示待开图确认 |
| Scarecrow | v1.0.15 | 稻草人与洒水器可放同一格 | 放置时自动 | ✅ 日志确认（4 个 hook 就位，ready=1） |
| AutoFish | v1.6.11 | 自动钓鱼：咬钩、小游戏、收杆、重抛 | 手动抛竿一次后接管 | ✅ 日志确认（monReady=1，监控 hook 已装） |
| SaveGuard | v1.3.19 | 存档快照备份 + SHA-256 校验 | 启动后自动 | ✅ 日志确认（指纹通过，快照已发布） |
| MineHelper | v1.0.23 | 矿洞最多敲 5 块石头必出下一层 | 进洞自动 | ✅ 日志确认（补丁字节一致，读链通过） |
| HuntOneShot | v1.1.22 | 弓箭对猎物一击必杀 | `F6` | ✅ 日志确认（preflight OK，clamp=ON） |
| AutoPet | v0.6.15 | 每天自动抚摸全部家畜，可调好感倍率 | 进档即摸 / 每 8 分钟补扫 | ✅ 实测（首扫 11/11，写入后回读） |
| BirthdayReminder | v1.2.2 | 当天生日 NPC 屏幕提醒，送礼后自动隐藏 | 自动 | ✅ 日志确认（送礼 hook 已装） |

`✅` 表示 v1.33 已在游戏内加载并核对过日志（具体画面效果以实际游玩为准）；`🔧` 表示代码自检通过、界面效果待确认。

## 已知限制

- **仅支持 build 27130486**。游戏更新后所有 MOD 会主动检测指纹不符并安全停用（不崩溃，但功能不生效）。
- **MonsterMark 的"已收集"过滤未启用**。书页/机件的"是否已捡过"依赖三个未定位的访问器，已显式关闭（置 `0x0` + 空指针防护）。结果是**已收集过的书页/机件仍会显示标记**；怪物标记不受影响。
- **SaveGuard 的崩溃点硬化未启用**。v1.32 起目标函数签名已变（`+0` 期望 `4C` 实得 `28`），v1.33 沿用禁用策略，当前只做存档备份，不做崩溃拦截。
- **Scarecrow 依赖运行期字符串探测**。对象名偏移没有静态锚点，改为在几个候选偏移里找 `gimmick_` 开头的可读串；找不到时静默退回原版行为（不能同格），不会崩。
- **BirthdayReminder 的自定义字体缺失**时用系统回退字体，只影响外观。

## 源码结构

```
QoL-of-Village/
├── README.md
├── LICENSE                      MIT
├── install.bat                  一键安装（GBK 编码，cmd 直接双击；校验大小+头 64KB 哈希）
├── _qol_check.ps1               安装器辅助：算 village.exe 头 64KB SHA-256 前 8 字节
├── uninstall.bat                一键卸载
├── Mods/                        9 个 MOD（install.bat 从这里复制）
├── 游戏根目录/                   steam_api64.dll 加载器 + QoL_hot.json + qol_log.cfg
├── steam_api64.dll              桥接基座（MOD 加载器，178,176 字节）
├── releases/
│   └── VillageQoL_v1.33_build27130486.zip
├── docs/
│   ├── README_使用说明.md        玩家向说明书
│   ├── 技术复盘_v1.33适配记录.md  逐条地址的定位依据与踩坑
│   ├── RELEASE_NOTES_v1.33.md   发布说明
│   └── 文件清单.txt              逐文件 SHA-256
├── source/
│   ├── QoL_Shared/              共享框架（24 个模块）
│   ├── PluginTemplate/          新 MOD 脚手架
│   ├── ModManager/  MonsterMark/  Scarecrow/  AutoFish/  AutoPet/
│   ├── BirthdayReminder/  HuntOneShot/  MineHelper/  SaveGuard/
│   └── 源码说明.txt
└── tools/
    ├── build.py                 直接调 cl.exe 编译（不依赖 msbuild）
    ├── deploy.py                备份 + 部署 + 一键回滚
    ├── gen_manifest.py          生成文件清单
    ├── repack.py                打包 zip
    ├── qol_adapt.py             游戏更新适配全流程（plan/apply/verify/hot/build/deploy/new-release/package）
    └── (其余地址重定位 / 门禁复刻脚本，见 tools/README.md)
```

> `source/` 只放**已适配 v1.33 并验证过**的 MOD。原合集里的 AutoHarvest、ChestSort、Sower、SickleHarvest、SelfServiceStore、TimeFreeze、EyeFix、CameraZoom、AutoHarvest、ProductionAuto 等仍停留在 v1.30 地址，直接编译会装错 hook，**因此没有收录**。

## 共享框架（QoL_Shared）

| 模块 | 功能 |
|---|---|
| `logging.h/.cpp` | 文件日志（`故障日志\qol_<feature>.log`），FileShare 兼容读锁，运行时 `qol_log.cfg` 门控 |
| `exe_guard.h` | 统一版本闸门：`kSupportedExeSize` + `kSupportedExeTag` |
| `hook.h/.cpp` | Trampoline hook 安装 / 卸载，5 字节 + RIP 相对重定位 |
| `hotkey.h/.cpp` | 统一热键管理，键盘 + 手柄，运行时改键 |
| `hot_config.h/.cpp` | `QoL_hot.json` 地址热配置，每秒轮询 mtime 热重载 |
| `safe_call.h` | SEH 安全调用包装（隔离 `__try/__except`，规避 MSVC C2712） |
| `patch_safety.h` | FastRegion 区域缓存，降低频繁改写的验证开销 |
| `state.h/.cpp` | 状态感知暂停（载入 / 菜单期静默） |
| `budget.h` | 帧耗时探针，跨 DLL 共享 |

### 版本闸门有三套，改适配必须都改

这是本项目最容易踩的坑。`grep -rn "kSupportedExeSize\|18438664"` 一次找全：

| 文件 | 实现 | 覆盖 |
|---|---|---|
| `QoL_Shared/exe_guard.h` | size + tag | 其余全部 MOD |
| `MonsterMark/monstermark.cpp` | 自带 `VerifyExeBuild()`，全文件 SHA-256 | MonsterMark |
| `SaveGuard/saveguard.cpp` | 自带 `VerifyExeBuild()`，全文件 SHA-256 | SaveGuard |

只改共用的那个，另外两个会在第一个字节比较就 `return false`，日志里连 `mismatch` 都不打印——表现为"装上了但毫无效果"。

当前指纹：

```text
village.exe  size = 18455560 (0x1199A48)   ← 与 v1.32 相同，必须靠哈希区分
tag  = 0x49CFEB9E40B03F94                     (头 64KB SHA-256 前 8 字节)
sha256 = 3896339434828D0C87F035F78856E9A1BC40206B927E67C22C097732FB4297A2
```

## 构建

```bash
# 需要 MSVC 14.52 + Windows SDK 10.0.26100，路径见 tools/build.py 顶部 TC 常量
python tools/build.py              # 全部
python tools/build.py Scarecrow    # 单个
python tools/deploy.py             # 备份 + 部署到游戏 Mods\
python tools/deploy.py --rollback 20261206_195144
```

源码含 83 处 `__try/__except`，g++ / clang 编不过，必须 MSVC。所有文件 UTF-8 无 BOM、CRLF。

## 地址适配方法（摘要）

完整版见 `docs/技术复盘_v1.33适配记录.md`，要点：

1. **证据分级**：RTTI 链 > 期望字节唯一命中（位移通配）> 调用点 `E8/E9` 反算 > 簇偏移投票。
2. **簇偏移按代码区分段**，不能统一套用：0x0E/0x0F `+0xA20`、0x11 `+0xC20`、0x17 `+0x1150`、0x19 `+0x13A0`、0x1D `+0x1560`、0x21/0x2F/0x30 `+0x22B0`、0x4C `+0x2770`、0x75 `+0x2F00`。
3. **ICF 会破坏簇规律**：算出来的地址可能是 thunk，必须看 `vtable[0]` 指向。
4. **校验铁律**：新旧字节的差异**必须全部落在 rel32 / disp32 位移字节内**，非位移差异为 0 才算同一个函数。
5. **别信线性反汇编**：跳转表会让 capstone 失步漏引用，改用字节级扫描（`48/4C 8D xx` + `modrm & 0xC7 == 0x05`），且 `E8` 之外必须同时扫 `E9`。
6. **prologue 撞车时走字符串 → 注册序列**：`lea rdx,[fn]; call lua_pushcfunction` + `lea rdx,[name]; call lua_setfield`。
7. **没有字节锚点的结构体偏移不要写死**：改成运行期探测（Scarecrow 的 `gimmick_` 字符串扫描），失效能安全降级。

编译前先用 `tools/mm_verify.py`、`tools/sc_verify.py` 在 Python 里复刻 C++ 门禁跑一遍，比"编译 + 启动游戏 + 看日志"快两个数量级。

## 下次游戏更新：一键适配脚本

游戏再次更新时不用再逐个手写脚本，开发环境里跑 `qol_adapt.py`：

```bash
python qol/work/qol_adapt.py snapshot --build <当前build> --game-version <当前ver>   # 每个适配版完成后跑一次（当前 v1.33 已打基线）
python qol/work/qol_adapt.py plan --exe "<新 village.exe>"                          # 自动推导；输出 [待确认]/[复核]
python qol/work/qol_adapt.py apply --build <新build> --game-version <新ver> --dry-run
python qol/work/qol_adapt.py apply --build <新build> --game-version <新ver>
python qol/work/qol_adapt.py verify
python qol/work/qol_adapt.py hot && python qol/work/qol_adapt.py build
python qol/work/qol_adapt.py deploy
python qol/work/qol_adapt.py new-release --date-note "适配新版本"
```

自动推导覆盖：RTTI 结构链（TD/COL/vtable）、掩码指令签名、RIP 引用反查、字符串、字节字面量与簇 delta 消歧；推导不出的少数项列清单并生成 `adapt_overrides.json` 让人工补表。详见 `docs/qol_adapt_适配脚本说明.md`。

## 致谢

- **PHJ & 消失的清风** — 原 QoL 合集作者，本仓库的代码基础
- **BigL233** — 原始 MOD 源码作者（`Village_QoL_Mod`）
- **gloaming**（[gloam-ing/VillageInTheShade_Mods](https://github.com/gloam-ing/VillageInTheShade_Mods)）— 桥接基座 `steam_api64.dll` 加载器源码作者

---

> 本项目为个人兴趣开发的免费 MOD，不涉及任何商业用途。游戏版权归原开发者所有；MOD 不修改游戏核心数据，不改存档结构。转载或分享请注明出处。
