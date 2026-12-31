@echo off
setlocal
cd /d "%~dp0"
python -c "import sys; sys.exit(0 if sys.version_info[:2] == (3,8) else 1)"
if errorlevel 1 (
  echo Python 3.8 must be available on PATH.
  exit /b 1
)
python -m pip install -r requirements.txt
if errorlevel 1 exit /b 1
if not exist config.ini copy config.example.ini config.ini >nul
echo Installation step completed. Set username in config.ini.
exit /b 0
