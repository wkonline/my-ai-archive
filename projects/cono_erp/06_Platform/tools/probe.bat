@echo off
setlocal
set PYTHONUTF8=1
set PYTHONIOENCODING=utf-8

rem ==========================================================
rem  Kingdee read-only probe - Windows launcher
rem  NOTE: keep this file pure ASCII. Chinese text in a .bat
rem  breaks cmd.exe parsing (byte offset desync), and chcp
rem  inside a batch file makes it worse. All Chinese output
rem  comes from probe_kingdee.py, which handles Unicode.
rem
rem    probe.bat                      prompt for password, run
rem    probe.bat --dry-run            print SQL only, no DB
rem    probe.bat --list-drivers       list ODBC drivers
rem    probe.bat --exact-counts       exact row counts
rem    probe.bat --server .           run on the Kingdee server
rem    probe.bat --user sa --allow-admin
rem ==========================================================

set "HERE=%~dp0"
set "PY="

where python >nul 2>nul
if not errorlevel 1 set "PY=python"

if not defined PY (
    where py >nul 2>nul
    if not errorlevel 1 set "PY=py -3"
)

if not defined PY goto :nopython

echo Using Python:
%PY% --version
echo.

rem modes that do not need a database driver
if not "%~1"=="" for %%A in (%*) do (
    if /I "%%A"=="--dry-run" goto :run
    if /I "%%A"=="--self-test" goto :run
    if /I "%%A"=="--list-drivers" goto :run
)

%PY% -c "import pyodbc" >nul 2>nul
if not errorlevel 1 goto :run

%PY% -c "import pymssql" >nul 2>nul
if not errorlevel 1 goto :run

echo [INFO] No database driver found. Installing pyodbc ...
%PY% -m pip install pyodbc
if not errorlevel 1 goto :run

echo.
echo [INFO] pyodbc install failed. Trying pymssql (bundles its own driver) ...
%PY% -m pip install pymssql
if not errorlevel 1 goto :run

echo.
echo [ERROR] Could not install any driver. Options:
echo   1. No internet? use a mirror:
echo      %PY% -m pip install pyodbc -i https://pypi.tuna.tsinghua.edu.cn/simple
echo   2. Offline: download the wheel elsewhere, then
echo      %PY% -m pip install --no-index --find-links=wheels pyodbc
goto :fail

:run
%PY% "%HERE%probe_kingdee.py" %*
set "RC=%ERRORLEVEL%"
echo.
if "%RC%"=="0" (
    echo Done. Report saved under %HERE%probe_reports
) else (
    echo Finished with exit code %RC%, see messages above.
)
if "%~1"=="" pause
exit /b %RC%

:nopython
echo [ERROR] Python not found on PATH.
echo   1. Install Python 3.8 or newer: https://www.python.org/downloads/windows/
echo      Mirror if python.org is slow: https://mirrors.huaweicloud.com/python/
echo   2. During install, check "Add Python to PATH"
echo   3. Close this window, open a NEW command prompt, run: python --version
echo   4. Then run probe.bat again
goto :fail

:fail
if "%~1"=="" pause
exit /b 3
