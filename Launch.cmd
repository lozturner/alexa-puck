@echo off
title Alexa Launch
cd /d "%~dp0"

where python >nul 2>&1
if errorlevel 1 (
    echo Python not found. Install Python 3.10+ from python.org
    pause
    exit /b 1
)

if not exist ".venv\Scripts\python.exe" (
    echo Creating virtual environment...
    python -m venv .venv
)

.venv\Scripts\pip.exe install -q -r requirements.txt
start "" .venv\Scripts\pythonw.exe launcher.pyw
echo Alexa is running.
echo   Win+Shift+P = toggle
echo   Tray icon = right-click menu
timeout /t 2 >nul
