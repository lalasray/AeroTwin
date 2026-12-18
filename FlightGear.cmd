@echo off
setlocal
rem Double-click for Airbus. Run FlightGear.cmd Boeing for the 777.
rem FlightGear.cmd --check [Airbus|Boeing] checks the installation without launching.
set "FG_DIR=%LOCALAPPDATA%\FlightGear-Basic"
set "FG_HOME=%FG_DIR%\profile"
set "FG_ROOT=%FG_DIR%\fgdata_2024_1"
set "FG_EXE=%FG_DIR%\gpu\fgfs.exe"
set "CHECK_ONLY=0"
if /i "%~1"=="--check" (
    set "CHECK_ONLY=1"
    shift
)
if not "%~2"=="" goto usage
if /i "%~1"=="Boeing" goto boeing
if not "%~1"=="" if /i not "%~1"=="Airbus" goto usage
set "MODEL=A320-200-CFM"
set "PACKAGE=A320-family"
goto verify

:boeing
set "MODEL=777-300ER"
set "PACKAGE=777"

:verify
set "AIRCRAFT_DIR=%FG_DIR%\Aircraft\%PACKAGE%"
if not exist "%FG_EXE%" goto missing
if not exist "%FG_ROOT%\defaults.xml" goto missing
if not exist "%AIRCRAFT_DIR%\%MODEL%-set.xml" goto missing
if "%CHECK_ONLY%"=="1" (
    echo Found FlightGear and %MODEL% in "%FG_DIR%".
    exit /b 0
)

if not exist "%FG_HOME%\downloads" mkdir "%FG_HOME%\downloads" || exit /b 1
start "FlightGear" /d "%FG_DIR%" "%FG_EXE%" ^
    --fg-root="%FG_ROOT%" --download-dir="%FG_HOME%\downloads" ^
    --no-default-config --launcher=0 --aircraft-dir="%AIRCRAFT_DIR%" --aircraft=%MODEL% ^
    --prop:bool:/sim/model/occupants=false --geometry=1280x720 ^
    --prop:bool:/sim/ai/scenarios-enabled=false --disable-fullscreen ^
    --timeofday=noon --disable-sound --disable-ai-traffic --disable-ai-models ^
    --disable-real-weather-fetch --disable-terrasync --disable-random-buildings ^
    --disable-random-vegetation --disable-random-objects --disable-clouds3d ^
    --sentry=0 --fgcom=0 --proxy=127.0.0.1:1
exit /b %errorlevel%

:missing
echo FlightGear or %MODEL% is missing from "%FG_DIR%". 1>&2
if "%CHECK_ONLY%"=="0" pause
exit /b 1

:usage
echo Usage: FlightGear.cmd [--check] [Airbus^|Boeing] 1>&2
exit /b 2
