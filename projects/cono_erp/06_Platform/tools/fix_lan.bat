@echo off
REM One-shot: make the API reachable on the LAN, then restart it.
REM Usage: fix_lan.bat [port]
REM Steps: config.ini check -> [api] host 0.0.0.0 -> env.bat check -> restart
setlocal
set PORT=%~1
if "%PORT%"=="" set PORT=8001
cd /d "%~dp0.."

echo === 1/4 config.ini ===
if not exist config\config.ini (
    echo   not found, copying from config.example.ini
    copy config\config.example.ini config\config.ini >nul
    if errorlevel 1 goto fail
) else (
    echo   found
)

echo.
echo === 2/4 set [api] host = 0.0.0.0 ===
python tools\set_lan.py --config config\config.ini --port %PORT% --apply
if errorlevel 1 goto fail

echo.
echo === 3/4 passwords ===
if not exist config\env.bat (
    echo   [X] config\env.bat is missing, the service cannot start.
    echo       copy config\env.example.bat config\env.bat
    echo       edit it, then run fix_lan.bat again.
    goto fail
)
echo   config\env.bat found

echo.
echo === 4/4 restart ===
call tools\restart_api.bat %PORT%
exit /b 0

:fail
echo.
echo Stopped at the step above. Fix it and run fix_lan.bat again.
pause
exit /b 1
