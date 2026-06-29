@echo off
chcp 65001 >nul
setlocal enabledelayedexpansion

REM =====================================================
REM  QQ音乐解密工具 - 一键打包脚本 (Windows)
REM  双击运行即可生成 QQMusicDecrypter.exe
REM =====================================================

echo ============================================
echo   QQ音乐解密工具 - 一键打包
echo ============================================
echo.

cd /d "%~dp0"

REM === 1. 检查 Python ===
echo [1/5] 检查 Python...
python --version >nul 2>&1
if %errorlevel% neq 0 (
    echo.
    echo [ERROR] 未找到 Python!
    echo.
    echo 请先安装 Python 3.8+:
    echo   https://www.python.org/downloads/
    echo.
    echo ⚠ 安装时务必勾选 "Add Python to PATH"
    echo.
    pause
    exit /b 1
)
python --version
echo.

REM === 2. 安装 PyInstaller ===
echo [2/5] 安装 PyInstaller...
pip install pyinstaller -q
if %errorlevel% neq 0 (
    echo [ERROR] PyInstaller 安装失败, 尝试使用国内镜像...
    pip install pyinstaller -q -i https://pypi.tuna.tsinghua.edu.cn/simple
    if %errorlevel% neq 0 (
        echo [ERROR] 安装失败, 请检查网络连接
        pause
        exit /b 1
    )
)
echo PyInstaller 安装完成
echo.

REM === 3. 下载 ffmpeg (自动) ===
echo [3/5] 准备 ffmpeg...
if not exist "ffmpeg.exe" (
    echo 正在下载 Windows 版 ffmpeg (约 104MB)...
    curl -L -o ffmpeg.zip "https://www.gyan.dev/ffmpeg/builds/ffmpeg-release-essentials.zip" 2>nul
    if %errorlevel% neq 0 (
        echo [WARN] ffmpeg 下载失败, 尝试备用链接...
        curl -L -o ffmpeg.zip "https://github.com/BtbN/FFmpeg-Builds/releases/download/latest/ffmpeg-master-latest-win64-gpl.zip" 2>nul
    )
    if exist "ffmpeg.zip" (
        echo 正在解压 ffmpeg...
        powershell -Command "Expand-Archive -Path ffmpeg.zip -DestinationPath ffmpeg_temp -Force" >nul 2>&1
        for /r "ffmpeg_temp" %%f in (ffmpeg.exe) do copy "%%f" ".\ffmpeg.exe" >nul 2>&1
        rmdir /s /q ffmpeg_temp >nul 2>&1
        del ffmpeg.zip >nul 2>&1
    )
    if exist "ffmpeg.exe" (
        echo ffmpeg.exe 准备完成
    ) else (
        echo [WARN] 无法自动下载 ffmpeg, 将打包不含 ffmpeg 的版本
        echo        (运行时需手动安装 ffmpeg 到系统 PATH)
    )
) else (
    echo ffmpeg.exe 已存在, 跳过下载
)
echo.

REM === 4. 打包 ===
echo [4/5] PyInstaller 打包中 (需要几分钟)...
echo.

set FFMPEG_OPT=
if exist "ffmpeg.exe" (
    echo [INFO] ffmpeg.exe 将被打包进 EXE
    set "FFMPEG_OPT=--add-binary ffmpeg.exe;ffmpeg"
) else (
    echo [INFO] 未打包 ffmpeg, 用户需自行安装
)

pyinstaller --onefile --windowed ^
    --name "QQMusicDecrypter" ^
    --hidden-import tkinter ^
    --hidden-import tkinter.ttk ^
    --hidden-import tkinter.filedialog ^
    --hidden-import tkinter.messagebox ^
    --hidden-import queue ^
    --hidden-import threading ^
    --exclude-module matplotlib ^
    --exclude-module numpy ^
    --exclude-module pandas ^
    --exclude-module PIL ^
    --exclude-module cv2 ^
    %FFMPEG_OPT% ^
    qqmusic_decrypt.py

if %errorlevel% neq 0 (
    echo.
    echo [ERROR] 打包失败!
    echo 请检查是否被杀毒软件拦截, 或将项目文件夹加入白名单
    pause
    exit /b 1
)

REM === 5. 完成 ===
echo.
echo [5/5] ============================================
echo          ✅ 打包完成!
echo ============================================
echo.
echo   📦 生成文件:
for %%A in ("dist\QQMusicDecrypter.exe") do echo      %%~fA  (%%~zA 字节)
echo.
echo   🚀 使用方法:
echo      1. 将 dist\QQMusicDecrypter.exe 复制到任意位置
echo      2. 双击运行
echo      3. 拖入 QQ 音乐的加密音乐文件
echo      4. 点击"开始处理"即可
echo.
echo ============================================
pause
