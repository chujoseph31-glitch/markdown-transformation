@echo off
REM ============================================================
REM  一键打包 Markdown 转换器 → 独立 exe
REM  产物：dist\MarkdownConverter.exe（内置 pandoc，可在未装 pandoc 的电脑运行）
REM  PDF 渲染依赖目标电脑上的 Chrome / Edge（Windows 10/11 自带 Edge）
REM ============================================================
setlocal
cd /d "%~dp0"

REM ---- 定位 pandoc（参数优先 → PATH → winget 目录）----
set "PANDOC=%~1"
if "%PANDOC%"=="" for /f "delims=" %%i in ('where pandoc 2^>nul') do set "PANDOC=%%i"
if "%PANDOC%"=="" (
    for /r "%LOCALAPPDATA%\Microsoft\WinGet\Packages" %%i in (pandoc.exe) do (
        if not defined PANDOC set "PANDOC=%%i"
    )
)
if "%PANDOC%"=="" (
    echo [错误] 未找到 pandoc.exe。
    echo        请先安装 pandoc，或指定路径：build.bat "C:\path\to\pandoc.exe"
    pause
    exit /b 1
)
echo 使用 pandoc: %PANDOC%

REM ---- 打包 ----
python -m PyInstaller --noconfirm --clean --onefile --windowed ^
    --name MarkdownConverter ^
    --icon icon.ico ^
    --add-binary "%PANDOC%;." ^
    --collect-all customtkinter ^
    --collect-all tkinterdnd2 ^
    app.py

if errorlevel 1 (
    echo [错误] 打包失败。
    pause
    exit /b 1
)

echo.
echo ============================================================
echo  打包完成：dist\MarkdownConverter.exe
echo ============================================================
pause
