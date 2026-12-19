# Release notes — v1.33（适配 build 27130486）

**适用游戏版本**：《Village in the Shade / 静谧田园》Steam build **27130486**（2026-12-18 更新）
**发布包**：`VillageQoL_v1.33_build27130486.zip`（724,824 字节 / 27 项）
**ZIP SHA-256**：`6CE0999B6D7C2AB2D674AA2E83690B1C60469A096CFD1153B530321F47145E1A`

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
- 本版尚未在游戏内逐项复测；v1.32 的实测结论仅作参考。如遇异常请附 `故障日志\qol_*.log`。

## 升级安装

关闭游戏 → 用本包 `install.bat` 安装（旧版目录会自动让位到 `待用MOD\`），或手动：
1. 用包内 `Mods\` 替换旧的 9 个 MOD 目录（目录名版本号已变，旧目录可删除）；
2. 用包内 `游戏根目录\QoL_hot.json` 覆盖游戏根目录同名文件；
3. 不需要重新复制 `steam_api64.dll` 与 `steam_api64_org.dll`（加载器未变）。
