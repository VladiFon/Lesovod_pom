@echo off
setlocal DisableDelayedExpansion
set "PYTHONUTF8=1"
set "ROOT=%~dp0.."
if not defined LESOVOD_BACKUP_PYTHON set "LESOVOD_BACKUP_PYTHON=%ROOT%\backend\venv\Scripts\python.exe"
if not exist "%LESOVOD_BACKUP_PYTHON%" (
    echo [backup] ERROR: Python not found
    exit /b 1
)
"%LESOVOD_BACKUP_PYTHON%" "%~dp0backup_verify.py" --env-file "%~dp0.env" --backup-root "%ROOT%\backups" --config-root "%ROOT%\backups-secrets"
if errorlevel 1 exit /b 1
exit /b 0
