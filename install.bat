@echo off
chcp 936 >nul 2>&1
setlocal enabledelayedexpansion
title 静谧田园 QoL Mod 套件 v1.33 - 安装器

set "PACK=%~dp0"
if "%PACK:~-1%"=="\" set "PACK=%PACK:~0,-1%"
set "EXE_SIZE=18455560"
set "EXE_TAG=49CFEB9E40B03F94"
set "GAME="
set "MODLIST=AutoFish AutoPet BirthdayReminder HuntOneShot MineHelper ModManager MonsterMark SaveGuard Scarecrow"

echo ==========================================================
echo    静谧田园 QoL Mod 套件 v1.33  ^|  安装器
echo    适用：build 27130486（village.exe 18,455,560 字节）
echo ==========================================================
echo.

rem ============ 0. 检查安装包完整性 ============
if not exist "%PACK%\Mods\" goto :err_pack
if not exist "%PACK%\游戏根目录\steam_api64.dll" goto :err_pack
if not exist "%PACK%\游戏根目录\steam_api64_org.dll" goto :err_pack

rem ============ 1. 定位游戏目录 ============
if not "%~1"=="" call :probe "%~1"
if not defined GAME call :from_uninstall_key
if not defined GAME call :from_steam_path
if not defined GAME call :from_drive_scan
if not defined GAME call :ask_manual
if not defined GAME goto :err_nogame

echo [游戏目录] %GAME%
echo.

rem ============ 2. 版本指纹校验（大小 + 头 64KB SHA-256 前 8 字节） ============
if not exist "%GAME%\village.exe" goto :err_badexe
for %%I in ("%GAME%\village.exe") do set "SZ=%%~zI"
set "VER_MISMATCH=0"
set "CHK="
set "CHKSZ="
set "CHKTAG="
if exist "%PACK%\_qol_check.ps1" (
    for /f "tokens=1,2,3" %%A in ('powershell -NoProfile -ExecutionPolicy Bypass -File "%PACK%\_qol_check.ps1" "%GAME%\village.exe" 2^>nul') do (
        set "CHK=%%A"
        set "CHKSZ=%%B"
        set "CHKTAG=%%C"
    )
)
if /i "%CHK%"=="OK" goto :chk_hash
if /i "%CHK%"=="SHORT" (
    echo [警告] village.exe 不足 64KB，不可能是正常的游戏主程序。
    goto :chk_size
)
echo [警告] 无法读取 village.exe 的头 64KB 哈希（系统组件不可用或辅助脚本缺失），改为仅按文件大小校验。
goto :chk_size

:chk_hash
if /i "%CHKTAG%"=="%EXE_TAG%" if "%SZ%"=="%EXE_SIZE%" goto :ver_ok
if not "%SZ%"=="%EXE_SIZE%" goto :ver_bad_size
echo [警告] village.exe 大小正确（%SZ% 字节），但头 64KB SHA-256 指纹不符！
echo        期望 tag：%EXE_TAG%（build 27130486 / v1.33）
echo        实际 tag：%CHKTAG%（%SZ% 字节）
echo        很可能是游戏还停在旧版本（v1.32 build 26775982 的 village.exe 也是 %EXE_SIZE% 字节，
echo        两者只能靠哈希区分），或者不是 Steam 原版 exe。
echo        请先在 Steam 里更新游戏：库 -^> 右键游戏 -^> 属性 -^> 已安装文件 -^> 验证文件完整性，
echo        更新完成后再重新运行本安装器。
echo        如果现在继续安装：启动游戏时 ModManager 会因指纹不符把 9 个 MOD 全部移进
echo        待用MOD\（不生效，但也不会崩）。
echo.
choice /c YN /n /m "  仍要继续安装吗？[Y=继续 / N=退出，推荐先更新游戏] "
if errorlevel 2 goto :abort
set "VER_MISMATCH=1"
goto :ver_done

:chk_size
if "%SZ%"=="%EXE_SIZE%" goto :ver_ok_sizeonly
:ver_bad_size
echo [警告] village.exe 大小 %SZ% 字节，不是预期的 %EXE_SIZE% 字节。
echo        说明游戏不是 build 27130486，本套 Mod 的地址是按该版本定位的，
echo        装上去大概率不生效，少数情况下可能崩溃。
echo        建议先在 Steam 里把游戏更新到最新，再重新运行本安装器。
echo.
choice /c YN /n /m "  仍要继续安装吗？[Y=继续 / N=退出] "
if errorlevel 2 goto :abort
set "VER_MISMATCH=1"
goto :ver_done

:ver_ok_sizeonly
echo [校验] village.exe 大小匹配（%SZ% 字节）；未能校验哈希，建议更新到最新后再确认
goto :ver_done

:ver_ok
echo [校验] 版本指纹匹配：build 27130486 / v1.33（大小 %SZ% 字节，tag %CHKTAG%）
:ver_done
echo.

rem ============ 3. 确认游戏未运行 ============
tasklist /fi "imagename eq village.exe" 2>nul | findstr /i "village.exe" >nul
if not errorlevel 1 (
    echo [错误] 检测到 village.exe 正在运行，请先完全退出游戏再安装。
    echo        任务管理器里确认没有 village.exe 残留后重试。
    goto :abort
)

rem ============ 4. 备份原版基座 ============
if exist "%GAME%\steam_api64_org.dll" goto :base_ready
if exist "%GAME%\steam_api64.dll" (
    ren "%GAME%\steam_api64.dll" "steam_api64_org.dll"
    echo [备份] 原版 steam_api64.dll 已改名为 steam_api64_org.dll
) else (
    copy /y "%PACK%\游戏根目录\steam_api64_org.dll" "%GAME%\steam_api64_org.dll" >nul
    echo [备份] 游戏目录没有 steam_api64.dll，已从安装包补入原版备份
)
:base_ready

rem ============ 5. 旧版让位 ============
set "ASIDE=0"
if not exist "%GAME%\Mods\" goto :copy_mods
for /d %%D in ("%GAME%\Mods\*") do (
    set "FN=%%~nxD"
    set "PFX=!FN!"
    for /f "tokens=1 delims=_" %%P in ("!FN!") do set "PFX=%%P"
    set "HIT="
    for %%M in (%MODLIST%) do (
        if /i "%%M"=="!PFX!" set "HIT=1"
    )
    if defined HIT (
        if not exist "%PACK%\Mods\!FN!\" (
            if not exist "%GAME%\待用MOD\" mkdir "%GAME%\待用MOD"
            move "%%D" "%GAME%\待用MOD\!FN!" >nul 2>&1
            if not errorlevel 1 (
                echo [让位] 旧版 !FN! 已移到 待用MOD\
                set /a ASIDE+=1
            )
        )
    )
)
if "%ASIDE%"=="0" echo [让位] 没有需要让位的旧版

rem ============ 6. 复制 Mod ============
:copy_mods
if not exist "%GAME%\Mods\" mkdir "%GAME%\Mods"
xcopy "%PACK%\Mods\*" "%GAME%\Mods\" /E /I /Y /Q >nul
if errorlevel 1 (
    echo [错误] 复制 Mod 失败，请检查游戏目录写权限（是否装在 C:\Program Files 下）。
    goto :abort
)
echo [复制] Mod 已复制到 %GAME%\Mods\

rem ============ 7. 复制加载器与配置 ============
copy /y "%PACK%\游戏根目录\steam_api64.dll" "%GAME%\steam_api64.dll" >nul
copy /y "%PACK%\游戏根目录\qol_log.cfg" "%GAME%\qol_log.cfg" >nul
copy /y "%PACK%\游戏根目录\QoL_hot.json" "%GAME%\QoL_hot.json" >nul
echo [复制] steam_api64.dll（加载器）、qol_log.cfg、QoL_hot.json 已就位
echo.

rem ============ 8. 结果核对 ============
echo ---------------- 安装结果核对 ----------------
set /a OKN=0
set /a BADN=0
for %%M in (%MODLIST%) do (
    set "FOUND="
    for /d %%D in ("%GAME%\Mods\%%M_v*") do (
        if exist "%%D\*.dll" set "FOUND=%%~nxD"
    )
    if defined FOUND (
        echo   [OK]   !FOUND!
        set /a OKN+=1
    ) else (
        echo   [缺失] %%M
        set /a BADN+=1
    )
)
echo ------------------------------------------------
echo   就绪 %OKN% 个，缺失 %BADN% 个
echo.

for %%I in ("%GAME%\steam_api64.dll") do set "LOADSZ=%%~zI"
if not "%LOADSZ%"=="178176" (
    echo [警告] steam_api64.dll 大小为 %LOADSZ% 字节，正常加载器应为 178,176 字节。
    echo        可能被其他软件覆盖了，请重新复制安装包里的文件。
    echo.
)

echo 安装完成。
echo   · 从 Steam 正常启动游戏即可，Mod 自动加载
echo   · 首次加载成功后游戏根目录会出现「故障日志」文件夹
echo   · 关闭日志：把 qol_log.cfg 里的 level=1 改成 level=0
echo   · 卸载：双击本目录下的 uninstall.bat
echo.
if "%VER_MISMATCH%"=="1" (
    echo [注意] 本次是在版本指纹不符的情况下强制安装的。
    echo        如果启动后发现 MOD 都被移进了 游戏根目录\待用MOD\，说明游戏版本不对：
    echo        请先在 Steam 更新/验证游戏，删掉 待用MOD\ 里那些文件夹，再重新运行本安装器。
    echo.
)
echo 详细说明见 README_使用说明.md
echo.
pause
exit /b 0


rem ================= 子过程 =================

:probe
set "P=%~1"
if "%P:~-1%"=="\" set "P=%P:~0,-1%"
if /i "%~nx1"=="village.exe" (
    for %%I in ("%P%") do set "GAME=%%~dpI"
    if "!GAME:~-1!"=="\" set "GAME=!GAME:~0,-1!"
    exit /b
)
if exist "%P%\village.exe" (
    set "GAME=%P%"
    exit /b
)
if exist "%P%\..\village.exe" (
    for %%I in ("%P%\..") do set "GAME=%%~fI"
    exit /b
)
echo [提示] 拖入的路径里没找到 village.exe：%P%
exit /b

:from_uninstall_key
for /f "tokens=2,*" %%a in ('reg query "HKLM\SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall\Steam App 3934250" /v InstallLocation 2^>nul ^| findstr /i "InstallLocation"') do set "GAME=%%b"
if defined GAME if not exist "%GAME%\village.exe" set "GAME="
if not defined GAME (
    for /f "tokens=2,*" %%a in ('reg query "HKLM\SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall\Steam App 3934250" /v InstallLocation 2^>nul ^| findstr /i "InstallLocation"') do set "GAME=%%b"
    if defined GAME if not exist "%GAME%\village.exe" set "GAME="
)
exit /b

:from_steam_path
set "STEAM="
for /f "tokens=2,*" %%a in ('reg query "HKCU\Software\Valve\Steam" /v SteamPath 2^>nul ^| findstr /i "SteamPath"') do set "STEAM=%%b"
if not defined STEAM exit /b
set "STEAM=%STEAM:/=\%"
if exist "%STEAM%\steamapps\common\Village in the Shade\village.exe" (
    set "GAME=%STEAM%\steamapps\common\Village in the Shade"
)
exit /b

:from_drive_scan
for %%D in (C D E F G H I J) do (
    if not defined GAME if exist "%%D:\SteamLibrary\steamapps\common\Village in the Shade\village.exe" set "GAME=%%D:\SteamLibrary\steamapps\common\Village in the Shade"
    if not defined GAME if exist "%%D:\Steam\steamapps\common\Village in the Shade\village.exe" set "GAME=%%D:\Steam\steamapps\common\Village in the Shade"
    if not defined GAME if exist "%%D:\Games\Steam\steamapps\common\Village in the Shade\village.exe" set "GAME=%%D:\Games\Steam\steamapps\common\Village in the Shade"
    if not defined GAME if exist "%%D:\SteamLibrary\steamapps\common\Village in the Shade\village.exe" set "GAME=%%D:\SteamLibrary\steamapps\common\Village in the Shade"
)
exit /b

:ask_manual
echo [提示] 没能自动找到游戏目录（Steam 装在非标准路径时会这样）。
echo        请把游戏的完整路径粘贴进来，例如：
echo        D:\Steam\steamapps\common\Village in the Shade
echo        也可以直接把 village.exe 拖到本窗口里回车。
echo        直接回车 = 放弃安装。
echo.
set "INPUT="
set /p "INPUT=  游戏目录: "
if not defined INPUT exit /b
set "INPUT=%INPUT:"=%"
call :probe "%INPUT%"
if not defined GAME (
    echo   路径无效，里面没有 village.exe，请重试。
    echo.
    goto :ask_manual
)
exit /b

:err_pack
echo [错误] 安装包不完整。
echo        请确认 install.bat 与 Mods\、游戏根目录\ 两个文件夹在同一层。
echo.
pause
exit /b 1

:err_nogame
echo [错误] 未指定游戏目录，安装已取消。
echo.
pause
exit /b 1

:err_badexe
echo [错误] %GAME% 里没有 village.exe。
echo.
pause
exit /b 1

:abort
echo.
echo 安装已取消，游戏目录未被修改。
echo.
pause
exit /b 1
