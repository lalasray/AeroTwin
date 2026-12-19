# AeroTwin

Generate fictional rare events for the **Airbus A320** and **Boeing 777**. Choose from 34,000 plans across 17 categories, customize a scenario, and record synchronized video and cockpit data in FlightGear.

[Open Studio](#open-scenario-studio) · [Find a conflict](#find-a-scenario-and-check-detection) · [View generated data](#generated-data-preview)

![FlightGear A320 departing Honolulu with chase, cockpit, left and right window views](docs/images/a320-departure.jpg)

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
3. Click **A detects a conflict** in the event list to jump to detection. In the [first replay](docs/images/encounter.png), detection occurs at **6.0 s** and modeled contact at **20.6 s**. Use **Next match** to try another case.

This search uses simulated encounters. For an instrument fault, choose **Air data** under **Category**, then **Intermittent speed disagreement** under **Quick → Event type**.

![Scenario Studio showing the A320 airspeed disagreement, route, event timeline and FlightGear recording button](docs/images/studio.png)

## Generate and open your data

1. [Set up FlightGear](docs/setup.md#set-up-flightgear) once, then close its window.
2. Choose a scenario or [load the pictured A320 example](docs/setup.md#record-your-first-flight). Click **Record this plan in FlightGear** and confirm. Keep the simulator visible.
3. File Explorer opens the new `runs/FG-*/` folder. Play **flight.mp4** and open **sensors.csv** in a spreadsheet. For encounters, check **detected_ms** in **live-tracks.csv** for each aircraft's first detection.

## Generated data preview

Compare `right-raw` with `right-shown` in the [A320 alignment sample](docs/examples/a320/alignment.csv). The right display reads **21.4 knots high** in the frame pictured above. Use `elapsed_ms` to find the frame in the video and `event_ms` for time since the roll trigger.

| Time after trigger | Source speed | Left display | Right display |
| ---: | ---: | ---: | ---: |
| 38.516 s | 194.7 kt | 194.7 kt | 194.7 kt |
| 42.516 s | 197.2 kt | 197.2 kt | **218.6 kt** |
| 47.016 s | 199.0 kt | 199.0 kt | 199.0 kt |

**[Browse recorded data](docs/examples/)** · [IMU and pressure](docs/examples/a320/sensors.csv) · [Cockpit controls](docs/examples/a320/controls.csv) · [Event timeline](docs/examples/a320/timeline.json) · [Aircraft tracks and detection times](docs/examples/encounter/live-tracks.csv)

[Illustrated setup guide](docs/setup.md) · [Sensor data and limitations](docs/live-capture.md) · [Technical reference](docs/reference.md)
