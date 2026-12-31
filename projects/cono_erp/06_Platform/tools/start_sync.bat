@echo off
REM Start the ERP sync scheduler in this window.
REM Usage: start_sync.bat
setlocal
cd /d "%~dp0.."

if exist config\env.bat (
    call config\env.bat
) else (
    echo [X] config\env.bat not found.
    echo     copy config\env.example.bat config\env.bat
    echo     then fill in the passwords.
    pause
    exit /b 1
)

echo Starting: python manage.py serve
echo Keep this window open. Close it or press CTRL+C to stop.
echo.
python manage.py serve
echo.
echo Scheduler exited with code %errorlevel%.
pause
