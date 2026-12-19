# AeroTwin

Generate fictional flight incidents for the **Airbus A320** and **Boeing 777**. Scenario Studio offers 34,000 plans in 17 categories. Customize a plan and record synchronized video, cockpit controls and sensor data in FlightGear.

[Open Studio](#open-scenario-studio) · [Record a flight](#generate-and-open-your-data) · [Sensor samples](#generated-data-preview) · [Conflict detection](#find-a-scenario-and-check-detection) · [Sources](#data-sources-and-software) · [Folders](#where-to-find-things)

![AeroTwin replay during gear retraction. Six FlightGear views show the A320, cockpit, windows and both pilots, with gaze targets and wrist motion below.](docs/images/crew-replay.png)

**A320 airspeed departures** include two animated pilots, six synchronized views, individual tracking videos, four virtual wrist IMUs and simulated gaze. The crew replay shows where each pilot looks and how their wrists move. [Full-resolution frame](docs/images/a320-monitoring-pilot.jpg) · [Crew model and limitations](docs/monitoring-pilot.md)

## Generated data preview

On this simulated Honolulu departure, the right airspeed display read high twice. The first officer started comparing displays at **40.000 s** and the captain at **40.925 s**. The captain noticed the second discrepancy first.

![Recorded airspeed errors of 23.3 and 15.2 knots, simulated gaze targets for both pilots and wrist angular speeds during gear selection and the first cross-check](docs/images/crew-plot.svg)

| Crew flight data | Recorded fields |
| --- | --- |
| [Wrist IMUs](docs/examples/crew/wrist-imu.csv) · [Gaze](docs/examples/crew/gaze.csv) | Acceleration and angular rate for each wrist, gaze direction, target and blink validity |
| [Pilot states](docs/examples/crew/pilot.csv) · [Full event log](docs/examples/pilot-events.json) | Control actions, display readings, cross-checks and recovery |
| [Cockpit sensors](docs/examples/crew/sensors.csv) · [Controls](docs/examples/crew/controls.csv) · [Frame timing](docs/examples/crew/alignment.csv) | Aircraft motion, pressure, switch positions and video timestamps |

The CSVs cover **30–61 seconds after the roll trigger**. The pilots and wearables are simulated. [See units and timing](docs/examples/).

## Open Scenario Studio

On Windows, install [uv](https://docs.astral.sh/uv/getting-started/installation/) and run these commands in PowerShell from the repository folder.

```powershell
uv venv --python 3.12.11 .venv
uv pip install --python .venv\Scripts\python.exe -r requirements.txt
& '.\Scenario Studio.cmd'
```

Next time, double-click **Scenario Studio.cmd**. Keep the terminal open. If the browser doesn't launch, open the local address printed there.

![Scenario Studio showing the A320 departure, event settings, six-view crew option and FlightGear recording button](docs/images/studio.png)

## Generate and open your data

1. [Set up FlightGear](docs/setup.md#set-up-flightgear) and close its window. In Studio, choose **Air data → Quick → Intermittent speed disagreement** or [load the pictured plan](docs/setup.md#record-your-first-flight).
2. Check **Animate both pilots and record six views**. TerraSync downloads missing scenery by default. For offline use, clear **Download missing scenery with FlightGear TerraSync**. Click **Record this plan in FlightGear**, confirm and keep the 2400 × 900 window visible.
3. File Explorer opens `runs/FG-*/`. Open **crew-review.html** to jump to crew actions. Keep **flight.mp4**, **captain.mp4** and **first-officer.mp4** beside it. Open the CSVs in a spreadsheet.

## Find a scenario and check detection

Under **Find a simulated outcome**, choose **Multi-aircraft collision** and **3 aircraft**. Click **Show example → Play**, then **A detects a conflict**. Use **Next match** to try another case. After recording, check `detected_ms` in your run’s `live-tracks.csv`. [Sample tracks](docs/examples/encounter/live-tracks.csv)

<details>
<summary>View a three-aircraft encounter plot</summary>

![Simulated separation, conflict detections and contact boundary for three aircraft](docs/images/encounter-plot.svg)

</details>

## Data sources and software

[1,025 investigation records](catalog/reports.jsonl) from the [UK AAIB](https://www.gov.uk/aaib-reports), [Australian ATSB](https://www.atsb.gov.au/investigations) and [US NTSB](https://www.ntsb.gov/investigations/Pages/investigations.aspx) inform scenario themes. The [Perth A320 investigation](https://www.atsb.gov.au/investigations/ao-2015-107) informed the airspeed example. [OurAirports](https://ourairports.com/data/) supplies [6,154 airports](catalog/airports.json).

The [Python generator](aerotwin/scenarios/scenario_bank.py) ranks reports and randomizes plans. [FlightGear](https://www.flightgear.org/), [JSBSim](https://jsbsim-team.github.io/jsbsim/) and [Nasal](aerotwin/flightgear/pilot_brain.nas) run the simulation. [windows-capture](https://github.com/NiiightmareXD/windows-capture), [OpenCV](https://opencv.org/), [FFmpeg](https://github.com/FFmpeg/FFmpeg) and [NumPy](https://numpy.org/) produce the recordings and sensor exports.

[Setup guide](docs/setup.md) · [Capture limits](docs/live-capture.md) · [Dependencies and licenses](docs/reference.md#dependencies-and-rights)

## Where to find things

Use **Scenario Studio.cmd** to create and record scenarios or **FlightGear.cmd** to fly manually.

| Looking for | Open |
| --- | --- |
| Batch generation and incident replays | [launchers/](launchers/) · [Shortcut guide](docs/reference.md#original-flight-and-replay-tools) |
| Flight recordings and saved plans | `runs/FG-*/` and `runs/studio/saved/` on your computer |
| Reports, airports and sample data | [catalog/](catalog/) · [docs/examples/](docs/examples/) |
| Studio and scenario generation | [Web interface](aerotwin/web/) · [Server](aerotwin/studio.py) · [Scenarios](aerotwin/scenarios/) |
| Aircraft, pilots and sensors | [FlightGear](aerotwin/flightgear/) · [Crew](aerotwin/crew/) · [Telemetry](aerotwin/telemetry/) · [Capture](aerotwin/capture/) |
| Configuration and tests | [config/](aerotwin/config/) · [tests/](tests/) |
