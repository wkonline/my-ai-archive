@echo off
REM One-shot: make the API reachable on the LAN, then restart it.
REM Usage: fix_lan.bat [port]
REM Steps: [api] host 0.0.0.0 (rebuild config if broken) -> env.bat check -> restart
setlocal
set PORT=%~1
if "%PORT%"=="" set PORT=8001
cd /d "%~dp0.."

echo === 1/3 set [api] host = 0.0.0.0 ===
REM --rebuild only acts when config.ini is missing, unreadable or broken.
REM A healthy config.ini is never overwritten.
python tools\set_lan.py --config config\config.ini --port %PORT% --apply --rebuild
if errorlevel 1 goto fail

echo.
echo === 2/3 passwords ===
if not exist config\env.bat (
    echo   [X] config\env.bat is missing, the service cannot start.
    echo       copy config\env.example.bat config\env.bat
    echo       edit it, then run fix_lan.bat again.
    goto fail
)
echo   config\env.bat found

echo.
echo === 3/3 restart ===
call tools\restart_api.bat %PORT%
exit /b 0

:fail
echo.
echo Stopped at the step above. Fix it and run fix_lan.bat again.
pause
exit /b 1
