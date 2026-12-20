@echo off
setlocal DisableDelayedExpansion
set "ENTRY=local_check.py"
set "MODE="
if /i "%~1"=="--self-test" (
 set "ENTRY=check_entry.py"
 set "MODE=--self-test"
)
if exist "%~dp0..\backend\venv\Scripts\python.exe" (
 "%~dp0..\backend\venv\Scripts\python.exe" -X utf8 -E -s -B "%~dp0%ENTRY%" %MODE%
) else (
 py -3.12 -X utf8 -E -s -B "%~dp0%ENTRY%" %MODE%
)
if errorlevel 1 (
 echo Python 3.12 + Tk required. Contact local IT.
 pause
 exit /b 1
)
