@echo off
REM Restart the ERP API: kill whatever listens on the port, then start it again.
REM Usage: restart_api.bat [port]    (default 8001)
setlocal enabledelayedexpansion
set PORT=%~1
if "%PORT%"=="" set PORT=8001
cd /d "%~dp0.."

echo Stopping the process listening on port %PORT% ...
set KILLED=0
for /f "tokens=5" %%p in ('netstat -ano ^| findstr /C:":%PORT%" ^| findstr /C:"LISTENING"') do (
    echo   taskkill /PID %%p /F
    taskkill /PID %%p /F >nul 2>&1
    set KILLED=1
)
if "!KILLED!"=="0" echo   nothing is listening on %PORT%, starting fresh
timeout /t 2 >nul

call "%~dp0start_api.bat" %PORT%
