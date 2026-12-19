@echo off
setlocal
rem Four views for Airbus. Single for the original pilot view. Boeing for the 777.
rem FlightGear.cmd --check [--no-scenery] [Airbus|Single|Boeing] checks the installation without launching.
set "FG_DIR=%LOCALAPPDATA%\FlightGear-Basic"
set "FG_HOME=%FG_DIR%\profile"
set "FG_ROOT=%FG_DIR%\fgdata_2024_1"
set "FG_EXE=%FG_DIR%\gpu\fgfs.exe"
set "CHECK_ONLY=0"
set "CACHE=%FG_DIR%\experiment\world\TerraSync"
set SYNC_ARGS=--enable-terrasync --terrasync-dir="%CACHE%"
set "VIEW_ARGS=--geometry=1280x720"
if /i "%~1"=="--check" (
    set "CHECK_ONLY=1"
    shift
)
if /i "%~1"=="--no-scenery" (
    set "SYNC_ARGS=--disable-terrasync --proxy=127.0.0.1:1"
    if exist "%CACHE%\Terrain" set SYNC_ARGS=--disable-terrasync --proxy=127.0.0.1:1 --fg-scenery="%CACHE%;%FG_ROOT%\Scenery"
    shift
)
if not "%~2"=="" goto usage
if /i "%~1"=="Boeing" goto boeing
if /i "%~1"=="Single" goto airbus
if not "%~1"=="" if /i not "%~1"=="Airbus" goto usage
if not exist "%~dp0aerotwin\flightgear\views.xml" (
    echo Missing aerotwin\flightgear\views.xml. 1>&2
    if "%CHECK_ONLY%"=="0" pause
    exit /b 1
)
set VIEW_ARGS=--geometry=1600x900 --config="%~dp0aerotwin\flightgear\views.xml" --prop:double:/sim/view[0]/config/pitch-offset-deg=0 --prop:double:/sim/view[0]/config/x-offset-m=0 --prop:bool:/controls/audio/headset-toggle=true
:airbus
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
if not exist "%CACHE%" mkdir "%CACHE%" || exit /b 1
start "FlightGear" /d "%FG_DIR%" "%FG_EXE%" ^
    --fg-root="%FG_ROOT%" --download-dir="%FG_HOME%\downloads" ^
    --no-default-config --launcher=0 --aircraft-dir="%AIRCRAFT_DIR%" --aircraft=%MODEL% ^
    --prop:bool:/sim/model/occupants=false --prop:bool:/sim/rendering/draw-mask/terrain=true %VIEW_ARGS% ^
    --prop:bool:/sim/ai/scenarios-enabled=false --disable-fullscreen ^
    --timeofday=noon --disable-sound --disable-ai-traffic --disable-ai-models ^
    --disable-real-weather-fetch %SYNC_ARGS% --disable-random-buildings ^
    --disable-random-vegetation --disable-random-objects --disable-clouds3d ^
    --sentry=0 --fgcom=0
exit /b %errorlevel%

:missing
echo FlightGear or %MODEL% is missing from "%FG_DIR%". 1>&2
if "%CHECK_ONLY%"=="0" pause
exit /b 1

:usage
echo Usage: FlightGear.cmd [--check] [--no-scenery] [Airbus^|Single^|Boeing] 1>&2
exit /b 2
