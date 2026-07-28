@echo off
REM Flora Agent — Windows Service Wrapper
REM This batch file is used by the Windows Service Control Manager (sc.exe).
REM Do not run directly — use "net start FloraAgent" or the Start Menu shortcut.

cd /d "%~dp0"
python.exe flora-agent-runner.py --service
