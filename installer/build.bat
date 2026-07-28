@echo off
REM Flora Agent Windows Installer Builder
REM Requires: Inno Setup 6+ (https://jrsoftware.org/isinfo.php)
REM Requires: Python 3.8+
REM
REM Usage: build.bat
REM Output: dist\FloraAgent-Setup-1.0.0.exe

setlocal enabledelayedexpansion
set SCRIPT_DIR=%~dp0
set DIST_DIR=%SCRIPT_DIR%dist
set SRC_DIR=%SCRIPT_DIR%src
set PYTHON_EMBED_URL=https://www.python.org/ftp/python/3.12.3/python-3.12.3-embed-amd64.zip
set PYTHON_ZIP=%SCRIPT_DIR%python-3.12.3-embed-amd64.zip
set PYTHON_DIR=%SCRIPT_DIR%python-3.12.3-embed-amd64

echo === Flora Agent Installer Builder ===
echo.

REM Step 1: Download embedded Python if not present
if not exist "%PYTHON_DIR%" (
    echo [1/5] Downloading embedded Python 3.12...
    powershell -Command "Invoke-WebRequest -Uri '%PYTHON_EMBED_URL%' -OutFile '%PYTHON_ZIP%'"
    if !ERRORLEVEL! neq 0 (
        echo ERROR: Failed to download Python. Check internet connection.
        exit /b 1
    )
    echo [2/5] Extracting Python...
    powershell -Command "Expand-Archive -Path '%PYTHON_ZIP%' -DestinationPath '%PYTHON_DIR%' -Force"
) else (
    echo [1/5] Python already downloaded.
    echo [2/5] Python already extracted.
)

REM Step 3: Enable pip in embedded Python
echo [3/5] Preparing embedded Python...
if not exist "%PYTHON_DIR%\_pip_ready" (
    copy "%PYTHON_DIR%\python._pth" "%PYTHON_DIR%\python._pth.bak" >nul 2>&1
    powershell -Command "(Get-Content '%PYTHON_DIR%\python._pth') -replace '#import site','import site' | Set-Content '%PYTHON_DIR%\python._pth'"
    copy "%PYTHON_DIR%\python._pth" "%PYTHON_DIR%\python312._pth" >nul 2>&1
    echo ready > "%PYTHON_DIR%\_pip_ready"
)

REM Step 4: Install PyInstaller and compile runner to .exe
echo [4/5] Compiling agent runner to .exe...
if not exist "%PYTHON_DIR%\Scripts\pyinstaller.exe" (
    "%PYTHON_DIR%\python.exe" -m pip install pyinstaller --quiet
)
if not exist "%DIST_DIR%" mkdir "%DIST_DIR%"
"%PYTHON_DIR%\Scripts\pyinstaller.exe" --onefile --distpath "%DIST_DIR%" --name flora-agent-runner --icon "%SRC_DIR%\flora.ico" --noconsole "%SRC_DIR%\flora-agent-runner.py"
if !ERRORLEVEL! neq 0 (
    echo WARNING: PyInstaller compilation failed, falling back to .py + Python interpreter.
    set COMPILE_EXE=
) else (
    echo   Compiled: %DIST_DIR%\flora-agent-runner.exe
    set COMPILE_EXE=1
)

REM Step 5: Compile Inno Setup installer
echo [5/5] Compiling installer...
set ISCC_PATH=C:\Program Files (x86)\Inno Setup 6\iscc.exe
if not exist "%ISCC_PATH%" (
    set ISCC_PATH=C:\Program Files\Inno Setup 6\iscc.exe
)
if not exist "%ISCC_PATH%" (
    echo WARNING: Inno Setup not found. Install from https://jrsoftware.org/isinfo.php
    echo.
    echo The compiled runner is ready at:
    echo   %DIST_DIR%\flora-agent-runner.exe
    echo.
    echo To compile the installer, right-click flora-agent.iss and select Compile.
    exit /b 0
)

if defined COMPILE_EXE (
    "%ISCC_PATH%" "%SCRIPT_DIR%flora-agent.iss" /dIncludeExe="%DIST_DIR%\flora-agent-runner.exe"
) else (
    "%ISCC_PATH%" "%SCRIPT_DIR%flora-agent.iss"
)
if !ERRORLEVEL! equ 0 (
    echo.
    echo === Build complete! ===
    echo Installer: %DIST_DIR%\FloraAgent-Setup-1.0.0.exe
) else (
    echo ERROR: Compilation failed.
    exit /b 1
)

endlocal
