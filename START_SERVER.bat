@echo off
cd /d "%~dp0"
if "%SAQSON_ADMIN_PASSWORD%"=="" (
  echo Please set SAQSON_ADMIN_PASSWORD before starting.
  echo Example for this window: set SAQSON_ADMIN_PASSWORD=YourLongUniquePassword
  echo Then run START_SERVER.bat again.
  pause
  exit /b 1
)
python --version
if errorlevel 1 (py -3.13 --version
  if errorlevel 1 (echo Python 3.13 was not found. Install it and enable PATH.& pause & exit /b 1)
  py -3.13 server.py
) else (python server.py)
pause
