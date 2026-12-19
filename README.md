# AeroTwin

Generate fictional rare events for the **Airbus A320** and **Boeing 777**. Choose from 34,000 plans across 17 categories, customize a scenario, and record synchronized video and cockpit data in FlightGear.

![FlightGear A320 departing Honolulu with chase, cockpit, left and right window views](docs/images/a320-departure.jpg)

## Quick start

Already installed? Double-click **Scenario Studio.cmd**.

For a fresh checkout on Windows x64, install [uv](https://docs.astral.sh/uv/getting-started/installation/) and run these commands from the repository folder in PowerShell.

```powershell
uv venv --python 3.12.11 .venv
uv pip install --python .venv\Scripts\python.exe -r requirements.txt
& '.\Scenario Studio.cmd'
```

Keep the terminal open. Studio opens in your browser and works offline.

![Scenario Studio showing the A320 airspeed disagreement, route, event timeline and FlightGear recording button](docs/images/studio.png)

## Record a scenario

1. [Set up FlightGear](docs/setup.md#set-up-flightgear) once, then close its window.
2. Choose a scenario or [load the A320 example](docs/setup.md#record-your-first-flight). Adjust route, weather, traffic and timing.
3. Click **Record this plan in FlightGear**. Keep FlightGear visible until the output folder opens.

Each completed run in `runs/FG-*/` includes four-view video, timestamped events, controls, IMU and pressure data. Check `capture.json` for timing and simulation scope.

[Illustrated setup guide](docs/setup.md) · [Sensor data and limitations](docs/live-capture.md) · [Technical reference](docs/reference.md)
