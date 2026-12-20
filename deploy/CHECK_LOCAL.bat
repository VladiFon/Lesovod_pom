@echo off
setlocal
if exist "%~dp0..\backend\venv\Scripts\python.exe" (
 "%~dp0..\backend\venv\Scripts\python.exe" -X utf8 -E -s -B "%~dp0local_check.py"
) else (
 py -3.12 -X utf8 -E -s -B "%~dp0local_check.py"
)
if errorlevel 1 (
 echo Python 3.12 + Tk required. Contact local IT.
 pause
 exit /b 1
)
