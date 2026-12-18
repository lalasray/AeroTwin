# AeroTwin | Airliner investigations and replay

Double-click **index.html** to browse the library on its own in a browser, even without Python or FlightGear. This standalone file is also suitable for static web hosting. No site has been published.

Open **Incidents.cmd** on this Windows machine to browse the seven linked official reports and the latest verified cockpit replay. Search by place, event, aircraft or report ID. The library works offline. Opening an agency page uses the internet. No reports, images, logs or aircraft packages are uploaded.

**Run Incident.cmd** starts a fresh FlightGear experiment. Close other FlightGear sessions first. Leave the simulator view unchanged and wait through aircraft setup, instrument self-test and the 41-second scenario. The experiment closes its own FlightGear process and opens a verified, self-contained HTML replay in the default browser. The replay has a time slider, five phase buttons, the original frame, an enlarged speed tape and the two primary display inputs. Use **See related reports** for the two conceptual references. Each attempt gets a new directory under runs. Failed attempts keep their diagnostic files. Incidents.cmd selects the latest completed run by telemetry modification time.

**FlightGear.cmd** still launches the unmodified Airbus A320-200. `FlightGear.cmd Boeing` selects the Boeing 777-300ER. Both commercial aircraft are installed separately. Only the A320 has a fictional scenario.

## Evidence and assumptions

[library.json](library.json) is a curated index with original summaries, local times where reported and links to the online findings. Each entry walks from the earliest relevant reported context to the outcome and investigation findings. The source reports remain with the [ATSB](https://www.atsb.gov.au/investigations) and [NTSB](https://www.ntsb.gov/investigations/Pages/investigations.aspx). Refer to the agencies’ terms for further use. These are selected cases with no denominator. No historical gap is filled with invented observations.

The [Perth A320 air-data investigation](https://www.atsb.gov.au/investigations/ao-2015-107) describes transient disagreements. The [Boeing 777 inertial-data investigation](https://www.atsb.gov.au/investigations/200503722) describes conflicting indications. Only these broad themes carry into [scenario.json](scenario.json). The assistant proposed a ground exercise, the left channel, 24 m/s peak and the five intervals. The local run has no inference dependency. No model has access to simulator commands. The compiler accepts only bounded integer parameters for the fixed template. The experiment does not reproduce a specific accident, a physical probe failure, warning logic, crew actions or a complete flight.

| Time in scenario | Fictional display behaviour |
|---|---|
| 0–8 s | Compare the original two inputs |
| 8–14 s | Increase the offset on the left |
| 14–25 s | Hold the left offset at 24 m/s |
| 25–31 s | Decrease it to zero |
| 31–41 s | Observe both inputs after the offset has ended |

## Reproduction

The tested setup uses Windows x64 and CPython 3.12.11. The local helper environment lives in `%LOCALAPPDATA%\FlightGear-Basic\lab-venv`. To recreate it from a checkout, the command files also accept a local virtual environment.

```powershell
uv venv --python 3.12.11 .venv
uv pip install --python .venv\Scripts\python.exe -r requirements.txt
.\.venv\Scripts\Activate.ps1
ruff check .
ruff format --check .
python -m pytest -q
python review.py
python lab.py --simulate --no-open
python lab.py --no-open
```

`python review.py` rebuilds index.html from library.json and viewer.html.in with only the investigation library. `python review.py runs/<directory>` rechecks a recording and builds the combined report inside its folder. Camera tests require actual captures and skip in a clean checkout until a run is available. See [implementation status](docs/implementation-status.md).

## Dependencies and rights

- [FlightGear 2024.1.8](https://download.flightgear.org/release-2024.1/) is GPL software. Use the Windows x64 application files in `%LOCALAPPDATA%\FlightGear-Basic\gpu` with the matching data in `fgdata_2024_1`. The GPU installation uses the Windows graphics runtime and user-approved proprietary NVIDIA driver. This exception applies to FlightGear only. The incident launcher requires this GPU installation.
- Install the [2024 FGAddon packages](https://mirrors.ibiblio.org/flightgear/ftp/Aircraft-2024/) in the same base directory under Aircraft. Both contain GPL v2 license texts. A320-family revision 20376, aircraft version 2508, ZIP SHA-256 `173135d658b5c8c612a486aefc40d4932a4bd6cd7000315227c659b7da7befe6`. Boeing 777 revision 21707, ZIP SHA-256 `d18a3ca74534e1d80c27bdc12fc3e5e27d2f797276caa52a76acacadc136b71e`. These digests pin the tested packages. Retain their original notices. No third-party simulator assets or rendered frames are committed.
- CPython is PSF licensed. Pillow (MIT-CMU) handles JPEG validation and image comparisons. pytest, pluggy, iniconfig and Ruff use MIT terms. Packaging uses Apache-2.0 or BSD-2-Clause. Colorama and Pygments use BSD terms. [Version pins](requirements.txt) cover the tested Python environment. The viewer uses local HTML, CSS and JavaScript with no remote resources.

## Recording contract

FlightGear's internal JSBSim is the sole physics engine. A separate experiment/A320-family copy receives a Nasal display adapter in PFD.nas and suppresses four setup popup calls in acconfig.nas. The adapter changes the left primary display speed input after the display management computer. Original source readings, right display and controls are not written by the adapter. The 36-second settling delay begins when both display inputs have been observed and the aircraft configuration routine reports idle. The scenario clock uses integer milliseconds from FlightGear elapsed time. No random values are generated. Weather, startup and frame scheduling can affect readings between runs.

FlightGear's built-in HTTP interface is bound to 127.0.0.1 on a temporary port. The recorder only reads the property tree and simulator framebuffer. Other local applications could access this interface while FlightGear runs. Use a trusted local machine. Online weather, multiplayer, AI traffic, telemetry services and scenery downloads are not needed. The simulator is closed by process termination after capture. Save and reset behaviour is untested.

* samples.jsonl contains raw callback properties. left/right-raw and left/right-shown are input speeds before and after the display adapter in knots. gs is ground speed in knots and agl is simulator height above ground in feet. now, epoch and the two channel timestamps are milliseconds. The verifier also exports telemetry.csv in m/s and metres, with the simulation time in ms. The 5 m/s split threshold is illustrative.
* frames.jsonl indexes actual 1280 × 720 JPEGs with SHA-256, bounding property observations and host Unix nanoseconds around the request. Camera pose is the default aircraft view. Frame acquisition is asynchronous at up to about 1 Hz. Time brackets describe property samples around acquisition, not a calibrated exposure time. The speed tape stops scrolling below 30 kt. No value is inferred from pixels.
* Verification requires fresh inputs, stationary ground speed, monotonic telemetry with no gaps over one second, correct offset and recovery, frame brackets no wider than two seconds, image coverage of all phases with no interval over three seconds between capture starts and a visible change followed by a return in the left tape region. The image check compares luminance differences against baseline and does not decode individual numbers. This is an uncalibrated F1 experiment.
* args.json, info.json, provenance.json, scenario.json and summary.json describe the local run. Treat the local logs as private. The hashes detect corruption relative to the local manifest. They are not signatures.
