@echo off
setlocal
cd /d "%~dp0.." || exit /b 1
set "PY=%LOCALAPPDATA%\FlightGear-Basic\lab-venv\Scripts\python.exe"
if exist ".venv\Scripts\python.exe" set "PY=.venv\Scripts\python.exe"
if not exist "%PY%" (
    if /i not "%~1"=="--simulate" (
        start "" "%~dp0..\aerotwin\web\index.html"
        exit /b 0
    )
    echo Install the Python environment described in README.md first.
    pause
    exit /b 1
)
if /i "%~1"=="--simulate" (
    if /i "%~2"=="--no-scenery" (
        "%PY%" -m aerotwin.lab --simulate --no-scenery
    ) else (
        "%PY%" -m aerotwin.lab --simulate
    )
) else (
    "%PY%" -m aerotwin.lab
)
if errorlevel 1 (
    echo No new verified replay was opened. See the error above.
    pause
    exit /b 1
)
