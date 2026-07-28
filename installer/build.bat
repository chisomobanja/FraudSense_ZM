@echo off
REM Flora Agent Windows Installer Builder
REM Requires: Inno Setup 6+ (https://jrsoftware.org/isinfo.php)
REM Requires: PowerShell 5.1+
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
    echo [1/4] Downloading embedded Python 3.12...
    powershell -Command "Invoke-WebRequest -Uri '%PYTHON_EMBED_URL%' -OutFile '%PYTHON_ZIP%'"
    if !ERRORLEVEL! neq 0 (
        echo ERROR: Failed to download Python. Check internet connection.
        exit /b 1
    )
    echo [2/4] Extracting Python...
    powershell -Command "Expand-Archive -Path '%PYTHON_ZIP%' -DestinationPath '%PYTHON_DIR%' -Force"
) else (
    echo [1/4] Python already downloaded.
    echo [2/4] Python already extracted.
)

REM Step 3: Ensure pip can be used in embedded Python
echo [3/4] Preparing embedded Python...
if not exist "%PYTHON_DIR%\_pip_ready" (
    REM Add pip support by creating python._pth properly
    copy "%PYTHON_DIR%\python._pth" "%PYTHON_DIR%\python._pth.bak" >nul 2>&1
    REM Uncomment import site
    powershell -Command "(Get-Content '%PYTHON_DIR%\python._pth') -replace '#import site','import site' | Set-Content '%PYTHON_DIR%\python._pth'"
    copy "%PYTHON_DIR%\python._pth" "%PYTHON_DIR%\python312._pth" >nul 2>&1
    echo ready > "%PYTHON_DIR%\_pip_ready"
)

REM Step 4: Compile Inno Setup installer
echo [4/4] Compiling installer...
set ISCC_PATH=C:\Program Files (x86)\Inno Setup 6\iscc.exe
if not exist "%ISCC_PATH%" (
    set ISCC_PATH=C:\Program Files\Inno Setup 6\iscc.exe
)
if not exist "%ISCC_PATH%" (
    echo WARNING: Inno Setup not found at %%ISCC_PATH%%.
    echo Install Inno Setup 6 from https://jrsoftware.org/isinfo.php
    echo.
    echo The installer source is ready at:
    echo   %SCRIPT_DIR%flora-agent.iss
    echo   %SRC_DIR%\
    echo   %PYTHON_DIR%\
    echo.
    echo Run iscc.exe manually to compile.
    exit /b 0
)

"%ISCC_PATH%" "%SCRIPT_DIR%flora-agent.iss"
if !ERRORLEVEL! equ 0 (
    echo.
    echo === Build complete! ===
    echo Installer: %DIST_DIR%\FloraAgent-Setup-1.0.0.exe
) else (
    echo ERROR: Compilation failed.
    exit /b 1
)

endlocal
