@echo off
chcp 936 >nul 2>&1
setlocal enabledelayedexpansion
title 静谧田园 QoL Mod 套件 v1.32 - 卸载器

set "PACK=%~dp0"
if "%PACK:~-1%"=="\" set "PACK=%PACK:~0,-1%"
set "GAME="
set "STAMP="
set "TF=%TEMP%\qol_ts_%RANDOM%.tmp"
echo.>"%TF%" 2>nul
for %%i in ("%TF%") do set "TS=%%~ti"
del "%TF%" >nul 2>&1
if defined TS set "TS=%TS:/=%"
if defined TS set "TS=%TS::=%"
if defined TS set "TS=%TS:.=%"
if defined TS set "TS=%TS: =_%"
if defined TS set "STAMP=%TS%"
if not defined STAMP set "STAMP=R%RANDOM%"



echo ==========================================================
echo    静谧田园 QoL Mod 套件 v1.32  ^|  卸载器
echo ==========================================================
echo.

rem ============ 1. 定位游戏目录 ============
if not "%~1"=="" call :probe "%~1"
if not defined GAME call :from_uninstall_key
if not defined GAME call :from_steam_path
if not defined GAME call :from_drive_scan
if not defined GAME call :ask_manual
if not defined GAME goto :err_nogame

echo [游戏目录] %GAME%
echo.

tasklist /fi "imagename eq village.exe" 2>nul | findstr /i "village.exe" >nul
if not errorlevel 1 (
    echo [错误] 检测到 village.exe 正在运行，请先完全退出游戏。
    goto :abort
)

if not exist "%GAME%\steam_api64.dll" (
    echo [提示] 游戏目录里没有 steam_api64.dll，可能本来就没装过，或已被手动还原。
)

echo 请选择卸载方式：
echo   1 = 只还原原版 DLL，保留 Mods 文件夹（下次装回来更快）
echo   2 = 彻底清理，Mods 与配置整体移到 待用MOD_已卸载_%STAMP%\
echo.
choice /c 12 /n /m "  输入 1 或 2: "
if errorlevel 2 goto :full
if errorlevel 1 goto :dllonly

:dllonly
call :restore_base
if errorlevel 1 goto :abort
echo.
echo 已还原原版 DLL，Mods 文件夹保持不动（不会加载，因为加载器已被移除）。
echo.
pause
exit /b 0

:full
call :restore_base
if errorlevel 1 goto :abort

set "TRASH=%GAME%\待用MOD_已卸载_%STAMP%"
mkdir "%TRASH%" 2>nul
if not exist "%TRASH%" set "TRASH=%TEMP%\QoL_已卸载_%STAMP%"
if not exist "%TRASH%" mkdir "%TRASH%" 2>nul

if exist "%GAME%\Mods\" (
    move "%GAME%\Mods" "%TRASH%\Mods" >nul 2>&1
    if exist "%GAME%\Mods\" (
        echo [警告] Mods 文件夹移动失败，请手动删除。
    ) else (
        echo [清理] Mods 已移到 待用MOD_已卸载_%STAMP%\
    )
)
for %%F in (QoL_hot.json qol_hotkeys.txt qol_log.cfg) do (
    if exist "%GAME%\%%F" move "%GAME%\%%F" "%TRASH%\%%F" >nul 2>&1
)
echo [清理] QoL_hot.json / qol_hotkeys.txt / qol_log.cfg 已移走
echo.
echo 卸载完成。游戏根目录只剩 village.exe 与原版 steam_api64.dll。
echo 备份残留在：%TRASH%
echo 确认游戏正常后可以手动删掉这个文件夹。
echo 存档没有被改动过（存档在 %%APPDATA%% 下，与游戏目录无关）。
echo.
pause
exit /b 0


rem ================= 子过程 =================

:restore_base
if not exist "%GAME%\steam_api64_org.dll" (
    set "CURSZ=0"
    if exist "%GAME%\steam_api64.dll" for %%I in ("%GAME%\steam_api64.dll") do set "CURSZ=%%~zI"
    if "!CURSZ!"=="317080" (
        echo [跳过] steam_api64.dll 已经是 Valve 原版（317,080 字节），无需还原。
        exit /b 0
    )
    echo [错误] 找不到 steam_api64_org.dll（原版备份）。
    echo        当前 steam_api64.dll 可能已经是原版，也可能是别的东西。
    echo        建议：Steam 库 -^> 右键游戏 -^> 属性 -^> 已安装文件 -^> 验证文件完整性。
    exit /b 1
)
for %%I in ("%GAME%\steam_api64_org.dll") do set "ORGSZ=%%~zI"
if not "%ORGSZ%"=="317080" (
    echo [警告] steam_api64_org.dll 大小为 %ORGSZ% 字节，正常原版应为 317,080 字节。
    echo        这个备份可能不是 Valve 原版（例如是历史残留的旧版加载器）。
    choice /c YN /n /m "  仍要用它还原吗？[Y/N] "
    if errorlevel 2 exit /b 1
)
if exist "%GAME%\steam_api64.dll" del /f /q "%GAME%\steam_api64.dll" >nul 2>&1
ren "%GAME%\steam_api64_org.dll" "steam_api64.dll"
if exist "%GAME%\steam_api64_org.dll" (
    echo [错误] 还原失败，文件可能被占用。请关闭游戏和杀毒软件后重试。
    exit /b 1
)
echo [还原] steam_api64_org.dll 已改回 steam_api64.dll（Valve 原版）
exit /b 0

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
)
exit /b

:ask_manual
echo [提示] 没能自动找到游戏目录。
echo        请把游戏的完整路径粘贴进来，或直接把 village.exe 拖进本窗口后回车。
echo        直接回车 = 放弃。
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

:err_nogame
echo [错误] 未指定游戏目录，卸载已取消。
echo.
pause
exit /b 1

:abort
echo.
echo 卸载已取消。
echo.
pause
exit /b 1
