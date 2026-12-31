@echo off
REM Diagnose "connection refused" from another machine.
REM Usage: check_lan.bat [port]   (default 8001)
setlocal enabledelayedexpansion
set PORT=%~1
if "%PORT%"=="" set PORT=8001
cd /d "%~dp0.."

echo == 1. Config ==
if not exist config\config.ini (
    echo [X] config\config.ini not found.
    echo     Copy config\config.example.ini to config\config.ini first.
    goto end
)
findstr /B /C:"host" /C:"port" /C:"allowed_networks" config\config.ini
findstr /R /C:"^host *= *127\.0\.0\.1" config\config.ini >nul 2>&1
if not errorlevel 1 (
    echo [X] host = 127.0.0.1 - only this machine can connect.
    echo     Change it to 0.0.0.0 for LAN access.
)
findstr /C:"sqlite:" config\config.ini >nul 2>&1
if not errorlevel 1 (
    echo [i] Target DB is sqlite: this is the demo config, not the real platform DB.
    echo     Use config\config.example.ini for the real SQL Server database.
)

echo.
echo == 2. Listening on port %PORT% ==
set FOUND=0
for /f "tokens=2,5" %%a in ('netstat -ano ^| findstr /C:":%PORT%" ^| findstr /C:"LISTENING"') do (
    echo   local=%%a pid=%%b
    set FOUND=1
)
if "!FOUND!"=="0" (
    echo [X] Nothing listening on %PORT% - the service is not running.
    echo     Start it and read the output: python manage.py api
    goto end
)
echo   [i] local=127.0.0.1:%PORT% means this machine only.
echo       local=0.0.0.0:%PORT% is what LAN access needs.

echo.
echo == 3. Firewall rule ==
netsh advfirewall firewall show rule name="CONO ERP API %PORT%" >nul 2>&1
if errorlevel 1 (
    echo [X] No firewall rule for %PORT%.
    echo     Run as admin: tools\open_firewall.bat %PORT%
) else (
    echo   [OK] Firewall rule exists.
)

echo.
echo == 4. Health check on this machine ==
curl -s -m 3 http://127.0.0.1:%PORT%/health
if errorlevel 1 echo   [X] No answer on 127.0.0.1:%PORT%
echo.

echo == 5. This machine's LAN address ==
ipconfig | findstr /C:"IPv4"
echo   From another machine run:
echo     curl http://THE-IP-ABOVE:%PORT%/health

:end
echo.
echo Send this output if you need help.
endlocal
