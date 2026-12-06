# steam_api64.dll —— 桥接基座（MOD 加载器）

本文件不是 Valve 原版，而是**代理注入用的加载器**（178,176 字节）。

## 工作原理

游戏启动时，Windows 先按 exe 的导入表加载同目录的 `steam_api64.dll`。这个加载器接管加载流程：

1. 先把真正的 Valve 原版（已被改名为 `steam_api64_org.dll`）加载进来；
2. 把原版的所有导出函数**转发**给它，Steam 功能不受影响；
3. 顺带扫描游戏根目录的 `Mods\`，逐个校验 `modinfo.txt` 里的版本指纹，通过则 `LoadLibrary` 加载 MOD 的 DLL；
4. MOD 加载完，调用各自的 `mod_init` 装 hook，然后进入正常的 `mod_tick` 循环。

**游戏 exe 本身没有被修改**，`data.dat`、`data/` 也不碰。所以卸载就是"把 DLL 换回去"这么简单。

## 目录约定

```text
Village in the Shade\
├── village.exe
├── steam_api64.dll        ← 加载器（本文件，178,176 字节）
├── steam_api64_org.dll    ← Valve 原版备份（317,080 字节）
├── qol_log.cfg            ← 日志开关
├── QoL_hot.json           ← 地址热配置
├── qol_hotkeys.txt        ← 键位（自动生成）
├── 故障日志\               ← 首次加载成功后出现
└── Mods\
    └── <MOD名>_v<版本>\<MOD名>.dll + modinfo.txt
```

## 版本指纹

加载器与每个 MOD 都会校验 `village.exe`：

```text
size   = 18455560
tag    = 0xD59E672D305491BB
sha256 = A9076F80C1963102D7DA1A2630E005AD346F09FE8F7C6B0DE2A47B944890024EF
```

不符则**安全停用**（不装 hook、不加载 MOD），日志写 `unsupported exe; feature disabled safely`。这是设计行为，不是 bug —— 装到错误版本上宁可什么都不做，也不要乱改内存。

## 安全说明

- 加载器不含联网、不含遥测、不写注册表。
- 只读游戏目录与 `%APPDATA%` 下的存档（SaveGuard 会复制存档做快照，不修改原存档）。
- 源码：`gloam-ing/VillageInTheShade_Mods`（MIT，已归档）。

## 卸载

1. 关闭游戏；
2. 删除 `steam_api64.dll`；
3. 把 `steam_api64_org.dll` 改名回 `steam_api64.dll`；
4. （可选）删除 `Mods\`、`QoL_hot.json`、`qol_log.cfg`。

或直接双击 `uninstall.bat`。
