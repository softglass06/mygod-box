@echo off
chcp 65001 >nul
cd /d "%~dp0"
if exist "dist\神说沙盒.exe" (
  start "" "dist\神说沙盒.exe"
  exit /b
)
python -X utf8 server.py
pause
