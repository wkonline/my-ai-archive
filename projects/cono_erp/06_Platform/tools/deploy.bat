@echo off
rem Push this folder to another Windows machine via robocopy.
rem Examples:
rem   deploy.bat --host 192.168.1.50 --path "D$\cono_erp\06_Platform" --dry-run
rem   deploy.bat --host 192.168.1.50 --path "D$\cono_erp\06_Platform"
rem See OPERATIONS.md section 8 for details.
python "%~dp0deploy_push.py" %*
