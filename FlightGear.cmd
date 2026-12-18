@echo off
setlocal
rem Double-click to run, or use FlightGear.cmd --check to verify the installation.
set "FG_DIR=%LOCALAPPDATA%\FlightGear-Basic"
set "FG_HOME=%FG_DIR%\profile"
set "FG_ROOT=%FG_DIR%\fgdata_2024_1"
set "FG_EXE=%FG_DIR%\gpu\fgfs.exe"

if not exist "%FG_EXE%" goto missing
if not exist "%FG_ROOT%\defaults.xml" goto missing
if not exist "%FG_ROOT%\Aircraft\c172p\c172p-set.xml" goto missing
if /i "%~1"=="--check" (
    echo Found FlightGear and the Cessna 172P in "%FG_DIR%".
    exit /b 0
)

if not exist "%FG_HOME%\downloads" mkdir "%FG_HOME%\downloads" || exit /b 1
start "FlightGear" /d "%FG_DIR%" "%FG_EXE%" ^
    --fg-root="%FG_ROOT%" --download-dir="%FG_HOME%\downloads" ^
    --no-default-config --launcher=0 --aircraft=c172p ^
    --prop:bool:/sim/model/occupants=false --geometry=1280x720 ^
    --prop:bool:/sim/ai/scenarios-enabled=false --disable-fullscreen ^
    --timeofday=noon --disable-sound --disable-ai-traffic --disable-ai-models ^
    --disable-real-weather-fetch --disable-terrasync --disable-random-buildings ^
    --disable-random-vegetation --disable-random-objects --disable-clouds3d ^
    --sentry=0 --fgcom=0 --proxy=127.0.0.1:1
exit /b %errorlevel%

:missing
echo FlightGear or its Cessna 172P data is missing from "%FG_DIR%". 1>&2
if /i not "%~1"=="--check" pause
exit /b 1
