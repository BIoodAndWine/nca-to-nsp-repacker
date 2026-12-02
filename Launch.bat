@echo off
setlocal
cd /d "%~dp0"
where py >nul 2>&1
if not errorlevel 1 (
    py -3 app.py
    goto finish
)
where python >nul 2>&1
if not errorlevel 1 (
    python app.py
    goto finish
)
echo Install Python 3.9 or later from https://www.python.org/downloads/
pause
exit /b 1
:finish
if errorlevel 1 pause
