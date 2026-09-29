@echo off
:: HDMI Harness - the one file to click, on this or any other Windows computer.
:: First time (or after moving the folder / a new computer): installs everything, then connects.
:: Every other time: connects the TV straight away.
setlocal
set "APP=%~dp0"
set "VENV=%ProgramData%\HDMIHarness\venv"
if exist "%APP%state\setup_ok" if exist "%VENV%\Scripts\pythonw.exe" (
    "%VENV%\Scripts\python.exe" -c "import samsungtvws, win32gui, requests, psutil" >nul 2>&1
    if not errorlevel 1 (
        start "" "%VENV%\Scripts\pythonw.exe" "%APP%hdmi.py" connect
        exit /b 0
    )
)
powershell -NoProfile -ExecutionPolicy Bypass -File "%APP%bootstrap.ps1"
