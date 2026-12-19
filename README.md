# AeroTwin

Generate fictional flight incidents for the **Airbus A320** and **Boeing 777**. Scenario Studio offers 34,000 plans in 17 categories. Customize a plan and record synchronized video, cockpit controls and sensor data in FlightGear.

[Open Studio](#open-scenario-studio) · [Record a flight](#generate-and-open-your-data) · [Sensor samples](#generated-data-preview) · [Conflict detection](#find-a-scenario-and-check-detection) · [Sources](#data-sources-and-software) · [Folders](#where-to-find-things)

## Two flights with TerraSync scenery

### Honolulu · A320 airspeed disagreement

![Six FlightGear views of an A320 climbing over Honolulu during the second airspeed discrepancy, with the cockpit, both pilots and views of the mountains and coast.](docs/images/honolulu-crew.png)

The first officer cross-checks the airspeed during climb. At 55.712 s, the [right display shows 214.6 kt against a source reading of 200.3 kt](docs/examples/README.md#honolulu-crew-replay-with-terrasync). The replay pairs **six cameras** with simulated gaze and four wrist IMUs. [Load this flight](docs/setup.md#record-your-first-flight) · [Full-resolution frame](docs/images/honolulu-climb.jpg) · [Crew model](docs/monitoring-pilot.md)

### San Francisco · Three-aircraft collision scenario

![Six views from aircraft A over San Francisco Bay. The captain and first officer wear wrist sensors. Two other 777s are visible through the windshield and left window.](docs/images/sfo-crew.jpg)

Aircraft A detects the conflict at **7.0 s**. [Both pilots turn toward B](docs/images/sfo-crew-watch.png). B and C reach **modeled contact at 23.035 s**. [See the contact frame](docs/images/sfo-crew-contact.jpg) · [Load this flight](docs/setup.md#try-a-multi-aircraft-encounter) · [Studio preview](docs/images/sfo-studio.png) · [Gaze and wrist data](docs/examples/README.md#san-francisco-approach-with-terrasync) · [Recorded tracks](docs/examples/sfo/live-tracks.csv)

## Generated data preview

### 777 · Wrist gyroscope with simulated noise

The first officer’s left wrist was nearly still at **8.50–9.00 s**. Blue shows reference motion. Orange shows the **200 Hz device output** with vibration, bias, drift and noise. Green shows their difference. [Download the IMU sample](docs/examples/sfo/modeled-wrist-imu.csv) · [Model assumptions and limits](docs/instruments.md)

![First officer’s left wrist on the 777. The modeled Y-axis gyroscope fluctuates around the reference with a 0.000986 rad/s RMS difference.](docs/images/sfo-gyro-closeup.png)

Open **measurements/signals.html** in a Studio recording to compare signals. Use **measurements/imu.csv** for modeled readings. The crew replay and **wrist-imu.csv** show reference motion before device noise.

<details>
<summary>A320 · Cockpit accelerometer on the runway and in climb</summary>

The vertical acceleration difference was **0.336 m/s² RMS** during the fast ground roll and **0.079 m/s² RMS** in climb. [Comparison CSV](docs/examples/honolulu/sensor-comparison.csv) · [Climb plot](docs/images/sensor-climb.png)

![Honolulu runway roll with reference motion in blue, synthetic sensor readings in orange and their difference in green](docs/images/sensor-comparison.png)

</details>

### A320 · Crew response and wrist sensors

In the [Honolulu crew replay](docs/images/crew-replay.png), the first officer started comparing displays at **40.000 s** and the captain at **40.925 s**. The captain noticed the second discrepancy first.

The shaded half-seconds show how much wrist motion the full scale hides. The bottom row compares the modeled gyroscopes with the reference throughout both movements.

![A320 airspeed and gaze above the first officer’s and captain’s wrist speeds. Close-ups show 101 samples per wrist, followed by each sensor’s difference from the reference.](docs/images/crew-plot.svg)

| Crew flight data | Recorded fields |
| --- | --- |
| [Modeled wrist IMUs](docs/examples/crew/modeled-wrist-imu.csv) | Both wrists during gear selection (first officer, 30–35 s) and the first cross-check (captain, 39–44 s) |
| [Reference wrist motion](docs/examples/crew/wrist-imu.csv) · [Gaze](docs/examples/crew/gaze.csv) | Acceleration, angular rate, gaze direction, target and blink validity |
| [Pilot states](docs/examples/crew/pilot.csv) · [Full event log](docs/examples/pilot-events.json) | Control actions, display readings, cross-checks and recovery |
| [Cockpit sensors](docs/examples/crew/sensors.csv) · [Controls](docs/examples/crew/controls.csv) · [Frame timing](docs/examples/crew/alignment.csv) | Aircraft motion, pressure, switch positions and video timestamps |

The A320 reference files cover **30–61 seconds after the roll trigger**. The pilots and wearable sensors are simulated. [See units and timing](docs/examples/).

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
2. Leave **Animate both pilots and record six views** checked. All Studio plans include both pilots by default. TerraSync downloads missing scenery by default. For offline use, clear **Download missing scenery with FlightGear TerraSync**. Click **Record this plan in FlightGear**, confirm and keep the 2400 × 900 window visible.
3. File Explorer opens `runs/FG-*/`. Open **crew-review.html** to jump to crew actions. Keep **flight.mp4**, **captain.mp4** and **first-officer.mp4** beside it. Open **measurements/signals.html** for the sensor plots.

## Find a scenario and check detection

Under **Find a simulated outcome**, choose **Multi-aircraft collision** and **3 aircraft**. Click **Show example → Play**, then **A detects a conflict**. **Play** previews the tracks. **Record this plan in FlightGear** includes aircraft A’s crew and wearables. Use **Next match** to try another case. After recording, check `detected_ms` in your run’s `live-tracks.csv`.

<details>
<summary>View the San Francisco contact frame and detection timeline</summary>

![The left window shows both 777s at the simulated contact boundary above San Francisco Bay.](docs/images/sfo-crew-contact.jpg)

The lower-left view shows both 777s. The on-screen load warning belongs to aircraft A. Contact between B and C comes from their [recorded positions](docs/examples/README.md#san-francisco-approach-with-terrasync). The model does not simulate damage.

![Simulated separation, conflict detections and contact boundary for three aircraft](docs/images/sfo-plot.svg)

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
