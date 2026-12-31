@echo off
REM Open the CONO ERP API port in Windows Firewall.
REM Run as Administrator. Usage: open_firewall.bat [port] [remove]
setlocal
set PORT=%~1
if "%PORT%"=="" set PORT=8001
set RULE=CONO ERP API %PORT%

if /I "%~2"=="remove" goto remove

netsh advfirewall firewall show rule name="%RULE%" >nul 2>&1
if not errorlevel 1 (
    echo Rule already exists: %RULE%
    goto done
)

netsh advfirewall firewall add rule name="%RULE%" dir=in action=allow protocol=TCP localport=%PORT% profile=domain,private
if errorlevel 1 (
    echo.
    echo Failed. Right click this file and choose "Run as administrator".
    exit /b 1
)
echo Added rule: %RULE% (TCP %PORT%, domain and private networks only)
goto done

:remove
netsh advfirewall firewall delete rule name="%RULE%"
if errorlevel 1 (
    echo Rule not found: %RULE%
    exit /b 1
)
echo Removed rule: %RULE%

:done
echo.
echo Check from another machine:
echo   curl http://THIS-PC-IP:%PORT%/health
echo If it still fails, check that the service is listening on 0.0.0.0
echo and that both machines are on the same subnet.
endlocal
