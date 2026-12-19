@echo off
setlocal
cd /d "%~dp0"
set "PY=%LOCALAPPDATA%\FlightGear-Basic\lab-venv\Scripts\python.exe"
if exist ".venv\Scripts\python.exe" set "PY=.venv\Scripts\python.exe"
if not exist "%PY%" (
    echo Install the Python environment described in README.md first.
    pause
    exit /b 1
)
"%PY%" -m aerotwin.studio %*
if errorlevel 1 (
    echo Scenario Studio stopped. Check the message above.
    pause
    exit /b 1
)
