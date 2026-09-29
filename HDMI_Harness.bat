@echo off
:: HDMI Harness maintenance menu / commands:  HDMI_Harness.bat [command]   (e.g. selftest, diag, fix)
title HDMI Harness
set "VPY=%ProgramData%\HDMIHarness\venv\Scripts\python.exe"
if exist "%VPY%" (set "PY=%VPY%") else (
    where py >nul 2>&1 && (set "PY=py -3") || set "PY=python"
)
%PY% "%~dp0hdmi.py" %*
exit /b %errorlevel%
