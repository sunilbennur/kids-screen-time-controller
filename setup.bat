@echo off
setlocal
python "%~dp0setup.py"
if errorlevel 1 (
 echo Setup failed. Check that Python 3 is installed and available as python.
 exit /b 1
)
