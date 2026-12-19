# AeroTwin setup and first recording

[Back to AeroTwin](../README.md)

Design fictional rare events for the **Airbus A320-200** and **Boeing 777-300ER**, then record four or six synchronized views, cockpit controls and sensor data in FlightGear.

[Install Studio](#install-scenario-studio) · [Set up FlightGear](#set-up-flightgear) · [Record your first flight](#record-your-first-flight) · [Explore the data](#explore-the-data) · [Troubleshooting](#troubleshooting)

![A320 departing Honolulu in FlightGear. Clockwise from top left, chase camera, cockpit, right window and left window.](images/a320-departure.jpg)

*One frame from the [Honolulu departure example](examples/at-4cde0290ba04d5948dcf.json), 42.516 seconds after the roll trigger. The top row shows the chase camera and cockpit. The bottom row shows the left and right windows.*

**Already set up?** Double-click **[Scenario Studio.cmd](../Scenario%20Studio.cmd)** in the repository folder. Keep its terminal open. Choose a scenario and click **Record this plan in FlightGear** when you're ready to collect data.

## Install Scenario Studio

On Windows x64, install [Git](https://git-scm.com/downloads/win) and [uv](https://docs.astral.sh/uv/getting-started/installation/). Studio can browse, customize and preview plans without FlightGear. Install FlightGear when you want to capture video and telemetry.

Open PowerShell. Skip the first two commands if you're already in the repository folder.

```powershell
git clone https://github.com/lalasray/AeroTwin.git
Set-Location AeroTwin
uv venv --python 3.12.11 .venv
uv pip install --python .venv\Scripts\python.exe -r requirements.txt
& '.\Scenario Studio.cmd'
```

The first launch builds **34,000 fictional plans** across 17 categories, with 2,000 plans per category. Wait for the browser to open. If it doesn't, open the local address printed in the terminal. The port can change each time. Press **Ctrl+C** in the terminal to stop Studio.

![Scenario Studio showing an A320 intermittent airspeed disagreement, the PHNL to KLAX route, the capture button and planned timeline.](images/studio.png)

## Set up FlightGear

The recorder expects **FlightGear 2024.1.8** with specific aircraft files. It checks the executable and A320 files against known hashes. If both checks below already pass and you have launched FlightGear on this machine, skip to [your first recording](#record-your-first-flight).

```powershell
.\FlightGear.cmd --check Airbus
.\FlightGear.cmd --check Boeing
```

<details>
<summary><strong>First-time installation on Windows</strong></summary>

Use a second PowerShell window in the repository folder. These steps are for a fresh installation. Keep existing simulator installations separate.

1. Download the [Windows x64 application](https://download.flightgear.org/release-2024.1/flightgear-2024.1.8-windows-amd64.exe) and the [matching data archive](https://download.flightgear.org/release-2024.1/FlightGear-2024.1.8-data.txz) from the [FlightGear release directory](https://download.flightgear.org/release-2024.1/).
2. Download [A320-family.zip](https://mirrors.ibiblio.org/flightgear/ftp/Aircraft-2024/A320-family.zip) and [777.zip](https://mirrors.ibiblio.org/flightgear/ftp/Aircraft-2024/777.zip). Leave both ZIPs and the TXZ file in your Downloads folder. The [tested aircraft hashes](reference.md#dependencies-and-rights) identify the exact packages.
3. Install or extract the application. Find the **bin** directory containing **fgfs.exe**. The tested setup used the extracted application folder. When prompted below, paste its full directory path without quotation marks.
4. Run the following commands. They copy the application and its libraries, leaving out the bundled software OpenGL renderer so FlightGear can use the host GPU driver.

```powershell
$fg = Join-Path $env:LOCALAPPDATA 'FlightGear-Basic'
$downloads = Join-Path $HOME 'Downloads'
$bin = Read-Host 'Full path to the FlightGear bin folder'
if (!(Test-Path -LiteralPath "$bin\fgfs.exe")) { throw 'Choose the folder containing fgfs.exe' }
New-Item -ItemType Directory -Path "$fg\gpu","$fg\Aircraft" -Force | Out-Null
Get-ChildItem -LiteralPath $bin | Where-Object Name -ne 'opengl32.dll' |
    Copy-Item -Destination "$fg\gpu" -Recurse
tar.exe -xf "$downloads\FlightGear-2024.1.8-data.txz" -C $fg
tar.exe -xf "$downloads\A320-family.zip" -C "$fg\Aircraft"
tar.exe -xf "$downloads\777.zip" -C "$fg\Aircraft"
```

Check the folder layout. Keep the other application files alongside **fgfs.exe**.

```text
%LOCALAPPDATA%\FlightGear-Basic\
├── gpu\fgfs.exe
├── fgdata_2024_1\defaults.xml
├── Aircraft\A320-family\A320-200-CFM-set.xml
└── Aircraft\777\777-300ER-set.xml
```

Run the two checks above. Each should print **Found FlightGear** and the aircraft identifier. These checks verify paths. Startup and recording perform additional checks.

</details>

**Initialize the airport database once.** Double-click **[FlightGear.cmd](../FlightGear.cmd)**, wait until the A320 and runway load, then close FlightGear. This manual launcher also supports `.\FlightGear.cmd Boeing`. Use Studio for automated recording.

## Record your first flight

The example reproduces the **plan** used for the screenshot. An A320 departs Honolulu with Los Angeles as its planned destination. The right airspeed display diverges twice during climb. The observation ends 68 seconds after the roll trigger. AeroTwin records startup and the selected flight segment, so the example ends before arrival.

1. **Load the example.** In PowerShell, run the following from the repository folder. Refresh Studio and choose **Intermittent speed disagreement** under **Saved scenarios**.

   ```powershell
   New-Item -ItemType Directory -Path .\runs\studio\saved -Force | Out-Null
   Copy-Item .\docs\examples\at-4cde0290ba04d5948dcf.json .\runs\studio\saved\
   ```

2. **Check the plan.** Look for **PHNL → KLAX**, **Native A320 display fault** and **Right**. The first excursion begins at 39 seconds. For a different scenario, select a category and example number, then use the controls below.
3. **Prepare the scene.** Keep **Animate both pilots and record six views** checked for the [experimental crew, wrist sensors and gaze](monitoring-pilot.md). All Studio plans default to both pilots. Clear it for the original crew-free view. Close other FlightGear windows. **Download missing scenery with FlightGear TerraSync** is checked by default. Clear it to use only bundled and cached scenery.
4. **Record.** Click **Record this plan in FlightGear** and confirm. Leave FlightGear visible at its original size (2400 × 900 with crew, 1600 × 900 otherwise). Startup can look stationary. Allow several minutes for the flight and video export. The completed folder opens automatically.

| Studio control | What you can change |
| --- | --- |
| **Quick** | Event type, eligible aircraft, phase, intensity and outcome |
| **Flight** or **Edit route** | Search airports by city, name, ICAO or IATA code. Set UTC hour and traffic. |
| **Weather** or **Edit weather** | Visibility, wind, gusts, cloud cover, cloud base, temperature and pressure |
| **Advanced** | Event timing, additional cues where supported and the generation seed |

Editing a value pins it. **New variation** keeps pinned settings and resamples the rest. Click a pin to release it. **Save plan** keeps a local copy. **Download JSON** exports the design. Use the recording button to generate new RGB and cockpit data.

<details>
<summary>See the weather controls and the two timed airspeed excursions</summary>

![Weather controls for the Honolulu departure with 18,000 m visibility and a timeline showing the excursions beginning at 39 and 52.5 seconds.](images/weather.png)

</details>

<details>
<summary>Record the same plan from PowerShell</summary>

```powershell
.\.venv\Scripts\python.exe -m aerotwin.capture.studio_capture .\docs\examples\at-4cde0290ba04d5948dcf.json
```

The Studio recording command includes both pilots unless you add `--no-pilot`. TerraSync is on by default in Studio, the manual launcher and automated captures. It downloads scenery around the simulated aircraft as needed. The first visit can use significant bandwidth and disk space. Flights reuse the cache at `%LOCALAPPDATA%\FlightGear-Basic\experiment\world\TerraSync`.

For offline flights, append `--no-scenery` to the recording command above, or use `.\FlightGear.cmd --no-scenery Boeing` for a manual flight. The `--scenery` option still works with `python -m aerotwin.capture.studio_capture`.

</details>

## Try a multi-aircraft encounter

To replay the [San Francisco example](examples/at-1aadc24f080d5634108b.json), run these commands from the repository root and refresh Studio.

```powershell
New-Item -ItemType Directory -Path .\runs\studio\saved -Force | Out-Null
Copy-Item .\docs\examples\at-1aadc24f080d5634108b.json .\runs\studio\saved\
```

Choose **Converging tracks** under **Saved scenarios**. Check for **KLAX → KSFO**, three Boeing 777s and **Delayed** responses for B and C. Click **Play** for a track preview. To see the crew, leave **Animate both pilots and record six views** checked and click **Record this plan in FlightGear**. Open **crew-review.html** in the completed folder and select a traffic response. The two cameras on the right show aircraft A’s pilots. Open **measurements/signals.html** to compare their wrist sensors. The live encounter ends when B and C reach the model’s contact boundary.

<details>
<summary>See the San Francisco preview and detection timeline</summary>

![Studio at 15.2 seconds. Aircraft A has responded, and B and C are still converging.](images/sfo-studio.png)

</details>

### Find other cases

Under **Find a simulated outcome**, choose **Multi-aircraft collision**, select **3 aircraft** and click **Show example**. Use **Play** or drag the time slider. Change a response under **Aircraft involved** to see whether the outcome changes. **Next match** selects another case.

<details>
<summary>See a three-aircraft runway conflict in the browser preview</summary>

![Studio replay at 16 seconds showing three aircraft, their overhead tracks, response states and a contact prediction at 20.6 seconds.](images/encounter.png)

</details>

The browser preview uses a simplified motion model. **Record this plan in FlightGear** runs the controllers in the simulator. Only the primary aircraft has cockpit cameras and telemetry. Modeled contact ends the encounter. There is no damage simulation.

## Explore the data

Open the newest `runs/FG-*/` folder and check **capture.json** first. It reports the observed conditions, frame rate, timing gaps and automated checks. An incomplete folder without this file hasn't passed validation. Leave several GB free for images, telemetry and encoding.

| File | Use it to |
| --- | --- |
| [`measurements/signals.html`](instruments.md) | Compare original motion with virtual IMUs and pressure sensors. For modeled readings use the CSVs in `measurements/`. |
| `flight.mp4` and numbered JPEGs | Watch all views or access individual frames. |
| `captain.mp4`, `first-officer.mp4`, `wrist-imu.csv`, `gaze.csv` | Follow each pilot and inspect virtual wearables when crew recording is enabled. |
| `timeline.srt` and `timeline.json` | Follow timestamped events and captions. |
| `alignment.csv` | Match each image to event time and the nearest cockpit sample. |
| `readings.csv`, `controls.csv` and `dictionary.csv` | Inspect sampled properties, switches, controls and units. |
| `sensors.csv` and `sensor-info.json` | Inspect sensor values, validity flags and provenance. Native A320 departures also include `motion-sensors.csv`. |
| `live-tracks.csv` | Compare participant positions and responses in live encounters. |
| `studio-plan.json` and `info.json` | Review the requested plan, simulator configuration and GPU renderer. |

For the sample above, find `event_ms` near `42516` in `alignment.csv`. In the recorded frame, `right-raw` was **197.2 kt** and `right-shown` was **218.6 kt**. The left indication stayed at **197.2 kt**. Your frame times and speeds may vary.

**Interpret the capture scope before labeling data.** The catalogue counts plans. Some profiles drive native instruments, others generate separate experimental readings, and some flights use scripted motion. A virtual temperature excursion alone does not establish a physical fire. Missing native cabin pressure stays blank. The modeled estimate has its own column. See [sensor definitions and timing limits](live-capture.md).

## Troubleshooting

| Symptom | What to check |
| --- | --- |
| Studio closes or reports a missing module | Run the two `uv` commands again in the repository root. The launcher prefers `.venv`. |
| FlightGear or an aircraft is missing | Run both `--check` commands. Check for an extra nested `bin` or aircraft folder. |
| Airport database missing | Launch `FlightGear.cmd` once and wait for the runway before closing it. |
| The airport appears as ocean | Check internet access and the TerraSync checkbox. Allow time for the area to load, then retry using the cached tiles. Check the recorded terrain before using the footage. |
| The GPU or frame rate looks wrong | Check `sim/rendering/gl-renderer` in `info.json`. On a dual-GPU laptop, select the high-performance GPU for `gpu\fgfs.exe` in Windows graphics settings. Frame rate is measured in simulated seconds. |
| Capture stops or the output folder is incomplete | Check Studio's message and `fg.log`. Keep one FlightGear window open at its original size during recording. |

## Further reading

- [Technical reference, command-line tools and dependencies](reference.md)
- [FlightGear capture, synchronization and sensor validation](live-capture.md)
- [Plan coverage and five verified recordings](../catalog/live-coverage.json)
- [Implementation history and limitations](implementation-status.md)
