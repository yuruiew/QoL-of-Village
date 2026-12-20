# qol_adapt.py —— 游戏更新适配全流程脚本

面向仓库开发环境（`qol/work/`），把「游戏更新 → 9 个 MOD 重新适配」从十几个手写脚本收敛成一条流水线：

```
snapshot → plan → apply → verify → hot → build → deploy → new-release → package
```

脚本位置：`qol/work/qol_adapt.py`（仓库 `tools/qol_adapt.py` 为同步归档副本）。
依赖：Python 3 + `capstone`（`pip install capstone`；RTTI/反汇编签名用）。仅 Windows 上装有游戏 exe 与 MSVC 工具链的开发机可跑。

## 一、它自动做什么

| 阶段 | 做的事 |
|---|---|
| `snapshot` | 记录「当前已适配版本」基线：参考 exe 副本（`qol/ref/village_<ver>_build<build>.exe`）、源码里 131 个地址常量、63 个期望字节数组及其站点、4 个地址字面量/补丁点、12 条 E8 调用检查、6 组 RTTI 检查、各 MOD 版本号 |
| `plan` | 读取新 exe，逐个推导新地址：① RTTI 结构链（TypeDescriptor / COL / vtable 按类型名+mdisp 重新匹配）② 指令级掩码签名（RIP 位移、相对跳转、绝对地址通配）③ RIP 引用点反查（数据全局量/字符串/函数）④ 字符串直搜 ⑤ 簇 delta 与邻近一致性消歧。输出 `plan_latest.json` |
| `apply` | 仅当全部项有解（或已填 `adapt_overrides.json`）才动源码：常量声明、HotConfig_Register 默认值、期望字节数组（从新 exe 实读）、字面量/补丁点、`exe_guard.h` 闸门、MonsterMark/SaveGuard 的 SHA-256 数组与日志、版本闸门文案；自动每个 MOD 版本号 +1 |
| `verify` | 按当前源码 + exe 复刻各 MOD 自检（数组 memcmp、E8 调用目标、RTTI vtable 链、回调槽位、指纹闸门），全过才继续 |
| `hot` | 从源码 HotConfig_Register 重新生成 `QoL_hot.json` |
| `build` | 调 `build.py` 编译全部/指定 MOD |
| `deploy` | 备份旧 `Mods` 到 `qol/backup_mods/adapt_<ver>_<ts>/` → 换成新 DLL + `modinfo.txt`（新指纹）→ 更新游戏根目录 `QoL_hot.json` |
| `new-release` | 克隆上一版 `release/VillageQoL_*` 为新版本目录：重建 `Mods`、更新热配置、改 `install.bat`/`uninstall.bat` 的版本指纹与大小、机械替换 README 中的版本号、生成 `技术复盘_<ver>适配记录.md` 草稿，并打包 zip |
| `package` | 重生成 `文件清单.txt` 与 zip；可加 `--sync-repo` 同步 `repo_QoL-of-Village` 的 `Mods/docs/releases/tools` |

## 二、标准操作步骤

### 0）一次性：给当前已适配版本打基线（v1.33 已执行）

```bash
python qol/work/qol_adapt.py snapshot --build 27130486 --game-version v1.33
```

基线写入 `qol/work/adapt_state/baseline.json`，参考 exe 存 `qol/ref/`。**以后每次适配完成、实测通过后，要再跑一次 snapshot（用新版本号）把基线推进到最新版**，下一次更新才有旧 exe 可比对。

### 1）游戏更新后：先出方案

```bash
python qol/work/qol_adapt.py plan --exe "D:/Game/Steam/steamapps/common/Village in the Shade/village.exe"
```

- 输出 `常量 x/131 解析成功；数组 …；字面量 …/4；未解决 N`
- `[待确认]`：自动推导失败项，同时生成/合并 `qol/work/adapt_overrides.json`（键形如 `AutoFish/autofish.cpp::RVA_XXX`、`@fish_point:0`；值填十六进制或十进制新 RVA）
- `[复核]`：自动推导成功但置信度为 medium/low（典型是编译器克隆函数 prologue 撞车后靠 delta 选中的），需对照 `plan_latest.json` 人工核对或实机重点验证

### 2）人工补表（如有未解决项）

编辑 `qol/work/adapt_overrides.json`，把 `null` 换成新地址后重跑 `plan`（会保留已填值）→ `apply`。

### 3）落盘并自检

```bash
python qol/work/qol_adapt.py apply --build <新build> --game-version vX.Y --dry-run   # 先预览
python qol/work/qol_adapt.py apply --build <新build> --game-version vX.Y
python qol/work/qol_adapt.py verify --exe "D:/.../village.exe"
```

- `apply` 若仍有未解决项会中止且不改任何文件（`--force` 才强行继续，不推荐）
- 同指纹（自检/幂等）时无需传 `--build/--game-version`，且改 0 项
- `--no-bump` 可禁止自动递增各 MOD 版本号

### 4）编译、热配置、部署、打包

```bash
python qol/work/qol_adapt.py hot
python qol/work/qol_adapt.py build
python qol/work/qol_adapt.py deploy
python qol/work/qol_adapt.py new-release --date-note "适配新版本"
# 之后人工补齐文档，再 package --sync-repo（或 new-release 已自动打包）
python qol/work/qol_adapt.py package --sync-repo
```

也可以一次串起来：

```bash
python qol/work/qol_adapt.py all --exe "<新exe>" --build <build> --game-version vX.Y \
  --deploy --new-release
```

（`all` 不会替你填 overrides，也不会自动写 README/发布说明的叙事部分。）

### 5）收尾（脚本只做机械部分，仍需人工）

- `README_使用说明.md`：更新版本亮点、功能状态表、已知限制
- `docs/RELEASE_NOTES_<ver>.md`：发布说明、包大小与 ZIP SHA-256
- 测试 `install.bat` 的四条路径（真 exe / 同大小假 exe / 短 exe / 缺 `_qol_check.ps1`）
- `git add/commit/push` + `git tag -f <ver>`（及网页 Release 换附件）
- 实机进游戏核对 `故障日志/qol_*.log`
- 全部通过后：`python qol/work/qol_adapt.py snapshot --build <build> --game-version <ver>` 推进基线

## 三、产物与安全

- `qol/work/adapt_state/baseline.json`：基线（snapshot 生成）
- `qol/work/adapt_state/plan_latest.json`：最近一次推导（含每项方法、置信度、候选）
- `qol/work/adapt_overrides.json`：人工补表（仅未解决项时生成）
- `qol/ref/village_<ver>_build<build>.exe`：参考 exe 副本（约 18MB，本地保留，不入库）
- `apply --dry-run` 不写文件；正常 apply 只在无未解决项时写入，并在 `plan.applied` 记录改动文件/条数
- `deploy` 先把现有 `Mods` 整树备份到 `qol/backup_mods/` 再替换
- 发布 zip / 文档 / modinfo 写入前都会从 exe 实算大小、tag、SHA-256

## 四、当前局限

- 自动推导对「大量编译克隆」的函数（如 Lua 注册包装）可能命中多个同址模式候选；置信度不足会列为 unresolved 或 medium，需要人工补表/核对
- `new-release` 只生成文档草稿与机械替换，不写测试结论与功能叙述
- 期望字节数组站点依赖基线里记录的「数组 ↔ RVA/字面量」映射；新增 MOD 或新增自检数组时需在脚本 `TARGETS` / `ARRAY_SITES` 中补一行，再重跑 snapshot
- 脚本路径以开发目录结构为准（`qol/work` 所在仓库根）；放到其它机器时按 `qol/work/build.py` 的约定改顶部路径/工具链
