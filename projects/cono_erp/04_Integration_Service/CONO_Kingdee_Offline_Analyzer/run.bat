@echo off
setlocal
if "%~1"=="" (
  echo Usage: run.bat samples.json
  exit /b 1
)
python "%~dp0analyze_samples.py" --samples "%~1" --output "%~dp0CONO_Kingdee_Sample_Reports"
exit /b %errorlevel%
