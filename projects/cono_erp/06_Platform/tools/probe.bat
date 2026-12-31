@echo off
chcp 65001 >nul
setlocal

rem 金蝶账套只读探测 - Windows 启动脚本
rem 用法：
rem   probe.bat                  使用默认参数并提示输入密码
rem   probe.bat --dry-run        只打印 SQL，不连数据库（送审用）
rem   probe.bat --exact-counts   对范围内表执行精确计数

set HERE=%~dp0
set PY=python

where %PY% >nul 2>nul
if errorlevel 1 (
    echo [错误] 未找到 python，请先安装 Python 3.8 并加入 PATH。
    pause
    exit /b 3
)

%PY% -c "import pyodbc" >nul 2>nul
if errorlevel 1 (
    echo [提示] 缺少 pyodbc，正在安装...
    %PY% -m pip install pyodbc
    if errorlevel 1 (
        echo [错误] pyodbc 安装失败。请检查网络或使用离线安装包。
        pause
        exit /b 3
    )
)

%PY% "%HERE%probe_kingdee.py" %*
set RC=%ERRORLEVEL%
echo.
if %RC%==0 (
    echo 探测完成，报告已保存在 %HERE%probe_reports
) else (
    echo 探测结束，退出码 %RC%，请查看上方提示。
)
pause
exit /b %RC%
