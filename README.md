# AeroTwin

Generate fictional rare events for the **Airbus A320** and **Boeing 777**. Choose from 34,000 plans across 17 categories, customize a scenario, and record synchronized video and cockpit data in FlightGear.

[View plots](#generated-data-preview) · [Data sources and software](#data-sources-and-software) · [Open Studio](#open-scenario-studio) · [Find a conflict](#find-a-scenario-and-check-detection)

![FlightGear A320 departing Honolulu with chase, cockpit, left and right window views](docs/images/a320-departure.jpg)

## Generated data preview

**A320 departure from Honolulu.** The right airspeed display read **23.2 kt high**, recovered, then read **15.2 kt high**. The lower plots cover the 68-second departure window.

![FlightGear A320 data showing both airspeed errors, forward IMU readings and cabin versus outside pressure](docs/images/departure-plot.svg)

<details>
<summary>See throttle and landing gear commands</summary>

![Engine 1 throttle decreases during climb. The gear-down switch changes from 1 to 0 at 31.3 seconds.](docs/images/controls-plot.svg)

</details>

**Three-aircraft encounter.** A and B detected the conflict at **7.6 s** and C at **9.8 s**. B and C reached the simulated contact boundary at **24.441 s**, with their reference points still 45.9 m apart.

![Distance between B and C falls from 4.44 km to 45.9 m at modeled contact, 24.441 seconds into the encounter](docs/images/encounter-plot.svg)

[All samples and units](docs/examples/) · [Airspeed](docs/examples/a320/alignment.csv) · [IMU and pressure](docs/examples/a320/sensors.csv) · [Controls](docs/examples/a320/controls.csv) · [Timeline](docs/examples/a320/timeline.json) · [Aircraft tracks](docs/examples/encounter/live-tracks.csv)

## Data sources and software

**Real investigations inform the scenarios. FlightGear generates the measurements.** The [report index](catalog/reports.jsonl) contains [1,025 records](catalog/coverage.json) from the [UK AAIB](https://www.gov.uk/aaib-reports), [Australian ATSB](https://www.atsb.gov.au/investigations) and [US NTSB](https://www.ntsb.gov/investigations/Pages/investigations.aspx). [OurAirports](https://ourairports.com/data/) supplies [6,154 airports](catalog/airports.json).

The examples draw on the [Perth A320 airspeed investigation](https://www.atsb.gov.au/investigations/ao-2015-107) and [Edinburgh loss of separation](https://www.gov.uk/aaib-reports/aaib-investigation-to-boeing-737-800-ei-fjw-and-airbus-a320-214-oe-ivc). Routes, timing and outcomes are fictional.

| Stage | Tools |
| --- | --- |
| Scenario generation | The [Python](https://www.python.org/) [generator](scenario_bank.py) ranks related reports and randomizes plans using rules and a seed. |
| Simulation | [FlightGear](https://www.flightgear.org/) runs [JSBSim](https://jsbsim-team.github.io/jsbsim/) for native A320 departures and [Nasal controllers](live_traffic.nas) for encounters. |
| Recording | [windows-capture](https://github.com/NiiightmareXD/windows-capture) captures the window, [OpenCV](https://opencv.org/) encodes frames, [FFmpeg](https://github.com/FFmpeg/FFmpeg) builds the video and [NumPy](https://numpy.org/) computes motion-derived sensors. |

## Open Scenario Studio

Double-click **Scenario Studio.cmd** in the repository folder. Keep the terminal open. If the browser doesn't launch, open the local address printed in the terminal.

**First time on Windows?** Install [uv](https://docs.astral.sh/uv/getting-started/installation/), then run these commands in PowerShell from the repository folder.

```powershell
uv venv --python 3.12.11 .venv
uv pip install --python .venv\Scripts\python.exe -r requirements.txt
& '.\Scenario Studio.cmd'
```

## Find a scenario and check detection

1. At the top of Studio, under **Find a simulated outcome**, choose **Multi-aircraft collision** and **3 aircraft**.
2. Click **Show example**. Scroll down to the replay and click **Play**.
3. Click **A detects a conflict** to jump to detection. The [first browser replay](docs/images/encounter.png) is a different case from the chart above. Use **Next match** to try another.

This search uses simulated encounters. For an instrument fault, choose **Air data** under **Category**, then **Intermittent speed disagreement** under **Quick → Event type**.

![Scenario Studio showing the A320 airspeed disagreement, route, event timeline and FlightGear recording button](docs/images/studio.png)

## Generate and open your data

1. [Set up FlightGear](docs/setup.md#set-up-flightgear) once, then close its window.
2. Choose a scenario or [load the pictured A320 example](docs/setup.md#record-your-first-flight). Click **Record this plan in FlightGear** and confirm. Keep the simulator visible.
3. File Explorer opens the new `runs/FG-*/` folder. Play **flight.mp4** and open **sensors.csv** in a spreadsheet. For encounters, check **detected_ms** in **live-tracks.csv** for each aircraft's first detection.

For A320 airspeed scenarios, use **Animate both pilots and record six views** for [two tracking videos, four virtual wrist IMUs and simulated gaze](docs/monitoring-pilot.md). Open **crew-review.html** in the run folder to replay them.

[Illustrated setup guide](docs/setup.md) · [Sensor data and limitations](docs/live-capture.md) · [Dependencies and licenses](docs/reference.md#dependencies-and-rights) · [Technical reference](docs/reference.md)
