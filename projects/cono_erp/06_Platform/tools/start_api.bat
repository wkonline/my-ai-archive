@echo off
REM Start the ERP API and admin UI in this window.
REM Usage: start_api.bat [port]      (port default: from config.ini)
setlocal
set PORT=%~1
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

if "%CONO_ERP_API_KEY%"=="" (
    echo [X] CONO_ERP_API_KEY is empty. Fill it in config\env.bat
    pause
    exit /b 1
)
if "%CONO_ERP_ADMIN_KEY%"=="" (
    echo [X] CONO_ERP_ADMIN_KEY is empty. Fill it in config\env.bat
    pause
    exit /b 1
)

set PORTARG=
if not "%PORT%"=="" set PORTARG=--port %PORT%

echo Starting: python manage.py api %PORTARG%
echo Keep this window open. Close it or press CTRL+C to stop.
echo.
python manage.py api %PORTARG%
echo.
echo Service exited with code %errorlevel%.
pause
