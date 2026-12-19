@echo off
setlocal
cd /d "%~dp0"
set "PY=%LOCALAPPDATA%\FlightGear-Basic\lab-venv\Scripts\python.exe"
if exist ".venv\Scripts\python.exe" set "PY=.venv\Scripts\python.exe"
if not exist "%PY%" (
    if /i not "%~1"=="--simulate" (
        start "" "%~dp0index.html"
        exit /b 0
    )
    echo Install the Python environment described in README.md first.
    pause
    exit /b 1
)
if /i "%~1"=="--simulate" (
    if /i "%~2"=="--no-scenery" (
        "%PY%" lab.py --simulate --no-scenery
    ) else (
        "%PY%" lab.py --simulate
    )
) else (
    "%PY%" lab.py
)
if errorlevel 1 (
    echo No new verified replay was opened. See the error above.
    pause
    exit /b 1
)
