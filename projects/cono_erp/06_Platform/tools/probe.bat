@echo off
setlocal
chcp 65001 >nul
set PYTHONUTF8=1
set PYTHONIOENCODING=utf-8

rem ============================================================
rem 金蝶账套只读探测 - Windows 启动脚本
rem
rem   probe.bat                    提示输入密码后执行
rem   probe.bat --dry-run          只打印 SQL，不连数据库（送审用）
rem   probe.bat --list-drivers     列出已安装的 ODBC 驱动
rem   probe.bat --exact-counts     对范围内表执行精确计数
rem   probe.bat --server .         在本机（金蝶服务器）上直接跑
rem   probe.bat --user sa --allow-admin   临时用管理员账号探测
rem ============================================================

set "HERE=%~dp0"
set "PY="

where python >nul 2>nul && set "PY=python"
if not defined PY (
    where py >nul 2>nul && set "PY=py -3"
)
if not defined PY (
    echo [错误] 未找到 Python。请安装 Python 3.8 或更高版本，
    echo        安装时务必勾选 "Add Python to PATH"，然后重新打开命令行。
    goto :fail
)

rem --dry-run / --self-test / --list-drivers 不需要数据库驱动，直接放行
if not "%~1"=="" for %%A in (%*) do (
    if /I "%%A"=="--dry-run" goto :run
    if /I "%%A"=="--self-test" goto :run
    if /I "%%A"=="--list-drivers" goto :run
)

%PY% -c "import pyodbc" >nul 2>nul
if not errorlevel 1 goto :run
%PY% -c "import pymssql" >nul 2>nul
if not errorlevel 1 goto :run

echo [提示] 未检测到数据库驱动，正在安装 pyodbc ...
%PY% -m pip install pyodbc
if not errorlevel 1 goto :run

echo.
echo [提示] pyodbc 安装失败，改用 pymssql（自带驱动，无需系统 ODBC）...
%PY% -m pip install pymssql
if not errorlevel 1 goto :run

echo.
echo [错误] 两个驱动都装不上。可能原因：
echo   1. 这台机器无法访问外网（可指定国内镜像重试）：
echo      %PY% -m pip install pyodbc -i https://pypi.tuna.tsinghua.edu.cn/simple
echo   2. 需要先装 ODBC 驱动（金蝶服务器通常已自带 SQL Server Native Client）
goto :fail

:run
%PY% "%HERE%probe_kingdee.py" %*
set "RC=%ERRORLEVEL%"
echo.
if "%RC%"=="0" (
    echo 探测完成，报告在 %HERE%probe_reports
) else (
    echo 探测结束，退出码 %RC%，请查看上方提示。
)

rem 双击运行时才暂停，命令行调用不阻塞
if "%~1"=="" pause
exit /b %RC%

:fail
if "%~1"=="" pause
exit /b 3
