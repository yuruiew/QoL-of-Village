# Release notes — v1.33（适配 build 27130486）

**适用游戏版本**：《Village in the Shade / 静谧田园》Steam build **27130486**（2026-12-18 更新）
**发布包**：`VillageQoL_v1.33_build27130486.zip`（731,196 字节 / 28 项，2026-12-20 含安装器加固重打）
**ZIP SHA-256**：`56168BAF49DB977309C8D775F046229C519EF17D747897EBCA87E5E779754C22`

## 校验指纹

| 项 | v1.33（build 27130486） |
|---|---|
| `village.exe` 大小 | 18,455,560 字节（与 v1.32 相同） |
| 整包 SHA-256 | `3896339434828D0C87F035F78856E9A1BC40206B927E67C22C097732FB4297A2` |
| 头 64KB SHA-256 | `49CFEB9E40B03F94C7E975C9B0144CE4047BAA5848B8D78FC9E264A30D7CBBAE` |
| `game_tag`（modinfo） | `49CFEB9E40B03F94` |

## 本次更新

游戏自动更新到 build 27130486。`village.exe` 大小未变（18,455,560），但代码与数据整体有约 3 KB 改动。全部 9 个 MOD 已按新 exe 重新定位地址并重新编译：

| MOD | 新版本 | 说明 |
|---|---|---|
| AutoFish | v1.6.11 | 22 个 RVA 重定位 + 3 个期望字节数组重写 + 钓点坐标更新 |
| AutoPet | v0.6.15 | 7 个 RVA 重定位（RATE_MODIFIER `0x13EAE0`、STATUS_SETTER `0x15C980` 等） |
| BirthdayReminder | v1.2.2 | CLOCK_LEA `0x10C70E`、NPC_SEND_PRESENT `0x4CACA0` |
| MineHelper | v1.0.23 | CMP_IMM `0x1ADB0D`、JNE1/2 与 clock 链重定位 |
| MonsterMark | v1.1.5 | ~92 个 RVA + 12 个字节数组 + RTTI vtable 全量重定位；修正遗留的失效诊断回调表 |
| HuntOneShot | v1.1.22 | VT_HUNT `0xE454B8` 等 4 项 |
| SaveGuard | v1.3.19 | 仅更新指纹与文案（仍只启用备份/校验） |
| Scarecrow | v1.0.15 | 6 个 RVA 与 6 个期望字节数组重写；22 项门禁仿真全过 |
| ModManager | v1.2.27 | 仅版本号与日志文案（版本闸门读 `exe_guard.h`） |

### 其它

- **三套版本闸门**全部更新到新指纹（`QoL_Shared/exe_guard.h`、`MonsterMark` 与 `SaveGuard` 内联 SHA-256）。
- **`QoL_hot.json` 整表重新生成**：包含全部 MOD 的 190 个键，地址均为 v1.33；旧版热配置已失效，请勿混用（`install.bat` 会覆盖）。
- 9 个 `modinfo.txt` 的 `game_tag / game_build / game_version` 已同步更新，否则 ModManager 会把 MOD 判为不兼容移入 `待用MOD`。
- MonsterMark 文件顶部遗留的 47 个诊断回调 vtable 为多轮更新前的失效地址，本次改为新 exe 中真实存在的 ScriptCommand `MapSearchStatusInRect` 全对象回调 `0xE5C6B0`（只影响 F7 诊断与已退役的旧枚举路径；书/机件显示源是 `NightScanLiveMarks`）。
- 2026-12-20 实测：9 个 MOD 全部加载成功；修正了 MonsterMark 漏改的 `offsetLoadExpected`（自检恢复 `InstallNightMapMarkers = OK`）、AutoPet 日志新增 `readback=` 回读字段、SaveGuard 禁用提示文案版本号改为 v1.33（详见下方「实测修正」）。如遇异常请附 `故障日志\qol_*.log`。

## 升级安装

关闭游戏 → 用本包 `install.bat` 安装（旧版目录会自动让位到 `待用MOD\`），或手动：
1. 用包内 `Mods\` 替换旧的 9 个 MOD 目录（目录名版本号已变，旧目录可删除）；
2. 用包内 `游戏根目录\QoL_hot.json` 覆盖游戏根目录同名文件；
3. 不需要重新复制 `steam_api64.dll` 与 `steam_api64_org.dll`（加载器未变）。

## 实测修正（2026-12-20）

| 项目 | 现象 | 修正 |
|---|---|---|
| MonsterMark v1.1.5 | 首轮进档 `instruction/RTTI/vtable/call-chain check FAILED; feature disabled safely` | `offsetLoadExpected[22]`（`0x2F7E22`）数组未随新 exe 更新 → 按实读字节重写（`F3 44 0F 10 25 49 9F BB 00 41 0F 28 D4 F3 44 0F 10 0D 94 9C BB 00`），重编译后 `InstallNightMapMarkers = OK` |
| AutoPet v0.6.15 | 日志 `love 12 -> 19` 只是请求值，用户反馈“爱心没涨” | 爱心 = `clamp(love/400,0,5)`，每次 +7 仅约 2%/颗，属正常；`settled` 日志新增 `readback=` 真正回读 `love` 字段 |
| SaveGuard v1.3.19 | 禁用提示里仍写 `未适配 v1.32` | 文案改为 `v1.33`（仅文案，仅备份/校验不变） |

重打后各 DLL 变化：`autopet.dll`、`monstermark.dll`、`saveguard.dll`（其余 6 个不变）；`source/`、`docs/`、`releases/` 已同步。

## 安装器加固（2026-12-20）

| 项目 | 内容 |
|---|---|
| 现象 | 分享 v1.33 包给他人，安装后启动游戏 9 个 MOD 全被移进 `待用MOD\` |
| 原因 | ModManager 启动时按 `modinfo.txt` 的 `game_tag` 与当前 `village.exe` 头 64KB tag 比对，不符即移出；而 v1.32/v1.33 的 exe 大小同为 18,455,560 字节，旧 `install.bat` 只查大小没拦住 |
| 修改 | `install.bat` 改为「大小 + 头 64KB SHA-256 前 8 字节」校验，新增 `_qol_check.ps1`；哈希不符时提示可能是旧版 v1.32、引导 Steam 更新，并说明强行安装会被移进 `待用MOD\`（强制继续后结束再提示补救步骤）；辅助脚本缺失/系统组件不可用时退回大小校验并警告 |
| 验证 | 真 v1.33 exe（通过）、同大小错误内容 exe（拦截+可强制）、100 字节 exe（SHORT→退回大小校验）、缺失 `_qol_check.ps1`（退回大小校验）四条路径均实测通过 |

包内文件数 27 → 28（新增 `_qol_check.ps1`，`install.bat` 更新；其余 DLL/配置不变）。
