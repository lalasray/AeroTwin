# AeroTwin | Airliner investigations and replay

Double-click **index.html** to browse the library on its own in a browser, even without Python or FlightGear. This standalone file is also suitable for static web hosting. No site has been published.

Open **Incidents.cmd** on this Windows machine to browse the seven linked official reports and the latest verified cockpit replay. Search by place, event, aircraft or report ID. The library works offline. Opening an agency page uses the internet. No reports, images, logs or aircraft packages are uploaded.

**Run Incident.cmd** starts a fresh FlightGear experiment. Close other FlightGear sessions first. The aircraft stays still during startup and instrument self-test, which together can take over a minute. Keep the cockpit view unchanged. The A320 then accelerates automatically, lifts off and climbs. Recording begins before automatic aircraft startup. After setup the simulator records 68 seconds of runway roll and climb. The experiment closes its own FlightGear process and opens a verified, self-contained HTML replay in the default browser. Playback starts automatically unless the browser requests reduced motion. Choose **Jump to liftoff** to go to the first sample without main gear contact. The viewer also shows distance from the first recorded motion sample, height above ground, original frames, a magnified speed tape and both display inputs. You can replay at 1×, 2× or 4×. Use **See related reports** for the two conceptual references. Each attempt gets a new directory under runs. Failed attempts keep their diagnostic files. Incidents.cmd selects the latest completed four-view departure by telemetry modification time. Previously saved single-view replays remain accessible in their own HTML files.

**FlightGear.cmd** opens the stock A320-200 in four views for manual use. `FlightGear.cmd Single` keeps the single pilot camera. `FlightGear.cmd Boeing` selects the Boeing 777-300ER. Both commercial aircraft are installed separately. Only the A320 has a fictional scenario.

## One scenario from startup to recovery

The recording covers one fictional A320 departure. The aircraft begins on the runway with the engines stopped. The add-on uses its accelerated startup preset after an 18-second delay. Aircraft initialization, instrument self-test and spool-up precede the roll. The final event is display agreement during climb. The scenario has no gate departure, manual checklist, cruise or landing.

Open the latest replay with **Incidents.cmd**. Select a narrative entry to seek. The cards above the journal show the last measured aircraft and environmental state. Filter the property viewer by system, search a path or show only the latest changes. Go back to any earlier time to inspect the corresponding state. Keep these run files together for the export links.

| Local file | Contents |
|---|---|
| Incidents.html | Six phases, images, event text, time controls, instruments, aircraft and environment, property browser |
| flight.mp4 | 1600 × 900 H.264 four-view video with selectable English captions. Silent, irregular frame times, no generated intermediate views |
| scenario.md and timeline.srt | Time-stamped written account and caption track |
| flight-log.txt | Position, motion, engines, fuel, input readings, weather and key switch states at every property sample |
| controls.csv and changes.csv | Full sampled control states, plus the differences between consecutive control samples |
| readings.csv and dictionary.csv | All exported scalar properties by sample and a separate list of paths, native types and inferred units where known |
| telemetry.csv | Higher-frequency motion and primary display measurements during the 68-second departure in SI units |
| properties.txt | Raw delta stream with property definitions, timestamps, values, missing values and sample end markers |
| recording.json and movie.json | SHA-256 digests of the local streams, encoder identity, video digest and verified presentation timestamps |

The MP4, text, property CSVs and UI use the first camera request as zero. Negative property timestamps are real samples acquired before the first frame. The sim_ms column gives the underlying FlightGear elapsed clock. The 68-second motion log has its own zero at the runway trigger. Add `summary.epoch_ms - summary.video_origin_ms` to each telemetry.csv time to align with video. The last frame is held to the end of its acquisition bracket. Captures are shown at the start of their measured brackets. Exact exposure times and simultaneous sub-frame alignment are unknown.

[recorder.nas](recorder.nas) enumerates scalar fields under selected aircraft, avionics, controls, environment and physics branches. See its atRoots list. It resamples on a 0.5-second simulator timer and periodically discovers new paths. It skips account and server settings, the data-link configuration and recursive aliases. Numeric fields keep their model units. Some generic control fields have no physical A320 switch. Some switches, module-internal values, momentary changes between samples and on-screen markings are unavailable. Empty cells can mean missing values or empty strings. No absent observations are filled with estimates. The journal uses measured changes, model-specific flags and known fictional phase boundaries. The cockpit gear lever and the three position readings are checked separately.

## Cameras and terrain

Terrain is enabled by default. Scenery is read from the local FlightGear installation. TerraSync downloads remain disabled. The replay shows the terrain setting read from FlightGear at the beginning and end of acquisition. It cannot change the scenery already in the images.

The A320 uses [views.xml](views.xml) in both launchers. One FlightGear camera group renders four 800 × 450 viewports in a single 1600 × 900 window. This uses one simulation and one composite capture per timestamp. Click any tile to expand it, then click again to restore the grid. The camera buttons preserve the replay clock and the fullscreen button expands the monitor. In the live window leave the camera controls, window dimensions and master pilot view unchanged. These views are configured for the installed A320. The Boeing manual launcher retains its own single camera.

| Replay position | Camera | Offset x, y, z (m) | Heading, pitch (°) | Vertical field of view (°) |
|---|---|---|---|---|
| Upper left | Exterior chase | 27, 16, 61 | 35, −16 | 33 |
| Upper right | Full cockpit | 0, 0.13, 0.44 | 0, −19 | 78 |
| Lower left | Left window | −2.1, 0, 0 | 83, −14 | 51 |
| Lower right | Right window | 2.1, 0, 0 | −83, −14 | 51 |

Offsets are relative to the centred, level master camera and use the renderer's right, up and aft axes. Positive heading looks left. Both side cameras sit just outside the fuselage at cockpit height. This removes the interior from those images and shifts their perspective outboard relative to the seats. Their optics and physical mounting are uncalibrated. Full cockpit includes both sides of the panel, pedestal and overhead. The inset is enlarged from this wide view and has limited instrument detail.

## Evidence and assumptions

[library.json](library.json) is a curated index with original summaries, local times where reported and links to the online findings. Each entry walks from the earliest relevant reported context to the outcome and investigation findings. The source reports remain with the [ATSB](https://www.atsb.gov.au/investigations) and [NTSB](https://www.ntsb.gov/investigations/Pages/investigations.aspx). Refer to the agencies’ terms for further use. These are selected cases with no denominator. No historical gap is filled with invented observations.

The [Perth A320 air-data investigation](https://www.atsb.gov.au/investigations/ao-2015-107) describes transient disagreements. The [Boeing 777 inertial-data investigation](https://www.atsb.gov.au/investigations/200503722) describes conflicting indications. Only these broad themes carry into [scenario.json](scenario.json). The assistant proposed a simulated departure, the left channel, 24 m/s peak and the five intervals. The local run has no inference dependency. No model has access to simulator commands. The compiler accepts only bounded integer parameters for the fixed template. The experiment does not reproduce a specific accident, a physical probe failure, warning logic, crew actions or a complete flight.

| Time since roll trigger | Fictional display behaviour |
|---|---|
| 0–35 s | Runway acceleration, liftoff and climb before the discrepancy |
| 35–41 s | Increase the offset on the left |
| 41–52 s | Hold the left offset at 24 m/s |
| 52–58 s | Decrease it to zero |
| 58–68 s | Observe both inputs after the offset has ended |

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
- The Python imageio-ffmpeg wrapper 0.6.0 uses BSD-2-Clause terms. Its tested Windows wheel contains FFmpeg 7.1 with the GPLv3 build options. The movie encoder uses CPU libx264, CRF 16, four threads and no B-frames. FFmpeg decodes the result and checks every presentation timestamp at millisecond resolution. The replay can hold a still frame for several seconds. The image sequence has a variable cadence and no audio.
- CPython is PSF licensed. Pillow (MIT-CMU) handles JPEG validation and image comparisons. pytest, pluggy, iniconfig and Ruff use MIT terms. Packaging uses Apache-2.0 or BSD-2-Clause. Colorama and Pygments use BSD terms. [Version pins](requirements.txt) cover the tested Python environment. The viewer uses local HTML, CSS and JavaScript with no remote resources.

## Recording contract

FlightGear's internal JSBSim is the sole physics engine. A separate experiment/A320-family copy receives a Nasal display adapter in PFD.nas and suppresses four setup popup calls in acconfig.nas. The adapter changes the left primary display speed input after the display management computer. Original source readings, right display and controls are not written by the adapter. A second, separate script in [departure.nas](departure.nas) drives bounded model inputs on a simulator timer after the aircraft add-on completes startup. It uses simulated motion and unaffected airspeed feedback. It never sets aircraft position, speed or attitude. The display offset has no connection to this feedback. The test uses bundled PHNL 08R scenery with a zero wind request, the model’s takeoff preset and a 25-second delay from the after-start hook. The first display update with both channels present and at least 5 kt of ground speed establishes the roll epoch. The scenario clock uses integer milliseconds from FlightGear elapsed time. No random values are generated. Weather, startup and frame scheduling can affect readings between runs.

FlightGear's built-in HTTP interface is bound to 127.0.0.1 on a temporary port. The recorder only reads the property tree and simulator framebuffer. Other local applications could access this interface while FlightGear runs. Use a trusted local machine. Online weather, multiplayer, AI traffic, telemetry services and scenery downloads are not needed. The simulator is closed by process termination after capture. Save and reset behaviour is untested.

* samples.jsonl contains raw callback properties. left/right-raw and left/right-shown are input speeds before and after the display adapter in knots. gs is ground speed in knots and agl is simulator height above ground in feet. now, epoch and the two channel timestamps are milliseconds. Latitude and longitude use degrees in the raw logs. Pitch is positive nose up and roll positive right wing down, both in degrees. wow is the simulator gear[1] contact flag. The verifier exports telemetry.csv in m/s, metres, radians and ms. East and north are a local spherical projection from the first recorded sample with a 6,371,000 m Earth radius. The distance readout is horizontal displacement. Height above ground measures the aircraft reference point, so it is positive even on the runway. The 5 m/s split threshold is illustrative.
* startup.jsonl and frames.jsonl index actual 1600 × 900 JPEGs with SHA-256, bounding property observations and host Unix nanoseconds around the request. The copied views.xml and its SHA-256 in provenance.json identify the layout. Each of the four views shares the capture bracket. Asynchronous frame requests are at least 215 simulated ms apart. Actual spacing depends on load. Four views can reduce the recorded image rate to around one frame per second. Time brackets describe property samples around acquisition, not a calibrated exposure time. The speed tape stops scrolling below 30 kt. No value is inferred from pixels.
* Verification requires fresh inputs, a low-speed start, liftoff before divergence, sustained flight, more than 3 km of eastward travel, final height over 150 m, consistency between speed and position, monotonic telemetry with no gaps over one second, correct offset and recovery, departure frame brackets no wider than two seconds, image coverage of all phases with no interval over three seconds between capture starts and visible changes in each camera during the split and after recovery. Startup acquisition has separate limits of five seconds per bracket and six seconds between requests, including handover to the roll. Each frame is checked for blank or duplicate tiles. The median change metric compares each downsampled luminance tile with its initial tile. The verifier checks the layout digest, recorded camera names and terrain state. Display recovery is checked numerically because the speed tape continues moving. Runway drift is approximated by north displacement on the nearly eastbound strip, with a test limit of 18 m. These are software regression limits only. This is an uncalibrated F1 experiment. It stops during climb after the display readings agree again. There is no landing or navigation model validation.
* args.json, info.json, provenance.json, scenario.json and summary.json describe the local run. Treat the local logs as private. The hashes detect corruption relative to the local manifest. They are not signatures.
