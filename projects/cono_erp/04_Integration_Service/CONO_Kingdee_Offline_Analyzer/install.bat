@echo off
setlocal
python -c "import sys; print(sys.version); sys.exit(0 if sys.version_info[:2] == (3, 8) else 1)"
if errorlevel 1 (
  echo Python 3.8 is required for this package. Ensure python is on PATH.
  exit /b 1
)
echo Standard library only. No additional packages to install.
exit /b 0
