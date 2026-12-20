@echo off
setlocal
cd /d "%~dp0"
set "PY=%~dp0..\..\.venv\Scripts\python.exe"
if not exist "%PY%" set "PY=python"
"%PY%" navigation.py %*
if errorlevel 1 echo Bitte die Python-Umgebung laut README pruefen.
pause
