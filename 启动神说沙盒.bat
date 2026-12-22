@echo off
cd /d "%~dp0"
where python >nul 2>nul
if errorlevel 1 (
  echo Python was not found. Please install Python 3.
  pause
  exit /b 1
)
python -X utf8 server.py --data "%~dp0data04"
if errorlevel 1 pause
