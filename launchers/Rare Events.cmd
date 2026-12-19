@echo off
setlocal
cd /d "%~dp0.." || exit /b 1
set "PY=%LOCALAPPDATA%\FlightGear-Basic\lab-venv\Scripts\python.exe"
if exist ".venv\Scripts\python.exe" set "PY=.venv\Scripts\python.exe"
if not exist "%PY%" (
    echo Install the Python environment described in README.md first.
    pause
    exit /b 1
)
"%PY%" -m aerotwin.rare %*
if errorlevel 1 (
    echo Check the error above. Existing recordings were kept.
    pause
    exit /b 1
)
