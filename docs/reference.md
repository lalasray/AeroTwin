# AeroTwin reference

[Setup and first recording](setup.md) · [Studio capture and validation](live-capture.md)

## Scenario Studio

Double-click **Scenario Studio.cmd** on Windows to open the editor. Leave the terminal open while editing. The first launch builds **2,000 fictional plans in each of 17 categories** from the local catalogue. The studio uses the existing Python environment and an offline browser interface bound to 127.0.0.1 on a temporary port. It adds no packages or remote scripts. Close the terminal to stop it.

1. Choose a category. Browse by number or use the arrows. Each category includes four event types with 500 examples each.
2. Use **Quick** for event type, aircraft, phase, intensity, progression and final state. **Flight** sets the airport pair, UTC start hour and traffic. **Weather** sets the weather preset, visibility, wind, clouds, temperature and pressure. **Advanced** sets episode timing, secondary cues where available and the generation seed. Available choices depend on the event. Change event type before setting other fields.
3. Editing pins a field and its event type. Click the pin to keep or release a value. **New variation** resamples the remaining settings. Changing the event, weather or an earlier time may release dependent pins. **Reset** returns to the numbered example. Choosing another example replaces unsaved changes.
4. Add an optional title and notes. **Save plan** writes a local copy to runs/studio/saved. Reopen it from the saved list. **Download JSON** exports the current plan. **Category** downloads one JSONL file and **Download all plans** exports the complete collection and manifest. Saved edits are separate from the base collection.
5. The capability badge distinguishes plans, local encounter simulations, speed readouts and FlightGear recordings. Three A320 display profiles have speed readout CSV support. Select **Record this plan in FlightGear** to capture the current worldwide plan. **Use FlightGear departure preset** remains a separate option for the older checked Hawaii departure and interactive report. Titles and notes never become simulator inputs.

Plans describe brief observation windows. Their timestamps are integer milliseconds from the named window start. The three adapter profiles use the roll trigger. Other windows start within a selected flight phase. Their 1–5 intensity is an ordinal design setting. Pressure, smoke, weather, traffic, structural and other planning cues do not constitute physics, sensor readings or measured failure rates. The local motion model supports both airliners. Both aircraft support RGB capture. See the scope shown for the selected airliner and profile. Source links are ranked by topic, phase and aircraft matches, with the reviewed retrieval rules retained for the three display profiles. A source does not validate an individual plan.

### Collect RGB and cockpit data in FlightGear

Select a numbered case or make a custom design, including participant overrides. Read **FlightGear capture** above the preview. Close any existing FlightGear window and click **Record this plan in FlightGear**. Allow several minutes for startup, the observation window and export. Leave the camera and controls untouched. The completed folder opens automatically. The same recorder accepts a worldwide Studio export from the command line.

```powershell
python -m aerotwin.capture.studio_capture "runs/studio/saved/at-EXAMPLE.json"
# Use only cached and bundled scenery
python -m aerotwin.capture.studio_capture "runs/studio/saved/at-EXAMPLE.json" --no-scenery
```

Studio validates the saved plan against the generator. Scripts accept only catalogue fields, bounded settings and fixed property paths. The Windows launcher uses the existing local FlightGear installation, its navdata_2024_1.cache, stock 777, A320, Python, Pillow and imageio-ffmpeg. Run FlightGear once to initialize its airport database. The recorder prepares isolated aircraft copies under FlightGear-Basic/experiment/world. It patches the A320 display update and startup hook, and preserves the Boeing exterior in the chase view. The originals are unchanged.

**Check the scope before training on a run.** The recorder accepts all 68 profile definitions for their allowed aircraft. A recorded flight is evidence of the simulator state, and a plan label alone never establishes an observed failure.

| Recording mode | What the data represents |
| --- | --- |
| Native A320 departures | JSBSim controls motion. An automated pilot drives the departure. The sustained split, intermittent split and outage are injected into the actual A320 PFD display code. Source and displayed values are logged separately and checked at the PFD update times. |
| Live encounter | The simulator runs one point-mass controller per participant at 200 ms intervals and interpolates the poses for rendering. Detection, response and approximate swept contact are computed during the run. Only the primary has cockpit data. A contact ends the scenario. There is no post-impact simulation or separate full flight model for each participant. |
| Other scripted motion | A short ground, departure, climb, cruise, descent, approach or landing path drives the displayed pose. Startup occurs at the selected airport. There can be a position discontinuity at the start of an airborne segment. The flight model underneath may disagree with the driven pose. Exclude these runs from inertial or aerodynamic ground truth. |
| Model switch or weather command | The listed aircraft switch or weather input is commanded. Inspect the recorded system and environment response before assigning a label. The five A320 switch mappings are proxies. |
| Virtual bias or dropout | A separate instrument in FlightGear reads a live property and applies a configured synthetic error. See [capture_effects.py](../aerotwin/capture/capture_effects.py) for source paths and peak values. The native system, panel and RGB may be unchanged. |
| Experimental instrument | The secondary instrument uses the equations in [supplemental.py](../aerotwin/capture/supplemental.py). Examples include a filtered thermal transient, an injected switch test and a simulated trim demand with delayed response. Its clean reference may itself be synthetic. The physical aircraft, native instruments and exterior can remain unchanged. |
| Scenery object | FlightGear registers a bird group, animal or ground vehicle. The exported measurement is estimated slant range. Successful registration does not guarantee visibility in a particular camera. Contact, damage and animal behavior are outside this model. |

Approach, landing and descent start at the destination field. Other phases use the origin. The longest matching paved runway in the installed database is selected. Missing airport matches stop the launch. TerraSync requests missing scenery by default. Without scenery FlightGear may show ocean. Check the runway, observed weather and images, especially outside the bundled scenery. The airport mesh flag records a local file check only. A synthetic METAR describes wind, clouds, temperature, pressure and precipitation. Visibility is also supplied in metres. FlightGear can interpolate or override weather, and gusts or weather commands may have no visible effect.

Each new runs/FG-* folder contains the following files.

- **flight.mp4** and original 1600 × 900 JPEGs contain 800 × 450 chase, cockpit, left and right quadrants in reading order. The recorder uses the FlightGear window only. Keep it open and unminimized at its original size. The event clock can slow down to give the GPU more render opportunities. Expect variable frame spacing and substantial storage use. The movie holds samples without inventing intermediate imagery.
- **alignment.csv** links each RGB frame to the nearest property sample. Elapsed time starts at the first frame midpoint. Event time starts at the motion trigger. The row uses values from the preceding clock sample. **startup.jsonl** and **frames.jsonl** retain both samples and the capture timestamp. **clock.txt** contains the higher-rate simulator observations. Window presentation latency is unknown. See [timing and quality checks](live-capture.md).
- **readings.csv**, **controls.csv**, **changes.csv**, **dictionary.csv** and **properties.txt** preserve sampled properties at about two snapshots per simulator second. Missing values stay blank. The secondary channel is separate from original panel readings. Its unit and provenance appear under effect in info.json.
- **sensors.csv** and **sensor-info.json** contain native-model sensor exports on JSBSim A320 departures. All other runs use the motion-derived IMU and pressure stream here. On native departures that additional stream is **motion-sensors.csv** with **motion-sensor-info.json**. Native cabin pressure and the synthetic cabin pressure schedule have separate fields.
- **studio-plan.json**, **timeline.json**, **driver.xml**, **views.xml**, **args.json**, **info.json** and **capture.json** record planned cues, commands, camera layout, observed ranges, checksums and scope. In encounters **branch.json** is the offline reference and **live-tracks.csv** contains the measured online states. Captions describe planned events or checked encounter outcomes. Only folders with a completed capture.json passed the automated capture checks.

### Worldwide routes and weather

Click **Edit route**. Type an airport name, city, country, ICAO or IATA code into either endpoint. Choose a match or use the arrow keys and Enter. **New variation** randomizes unpinned fields. Selecting both endpoints keeps that route. The banner shows approximate great-circle distance. UTC hour 0 means midnight UTC. Background traffic is 0–2 aircraft, with 1–2 required for interacting traffic profiles.

**Edit weather** lets you select Fair, Overcast, Haze, Fog, Rain, Thunderstorm or Snow. Weather-dependent events narrow the list and add specific wind or turbulence conditions. Presets resample unlocked weather fields. Manual changes pin individual values and can deliberately create combinations outside a typical preset.

| Setting | Range |
| --- | --- |
| Visibility | 0–100,000 m, capped at 8,000 m for Reduced visibility |
| Headwind | −20 to 40 m/s, negative for tailwind. Headwind variation requires at least 2 m/s |
| Crosswind and gust increment | −35 to 35 m/s from the right and 0–35 m/s respectively |
| Cloud cover and base | 0–8 eighths and 0–15,000 m above ground |
| Temperature and pressure | −60 to 55 °C and 870–1,085 hPa |

The [offline catalogue](../catalog/airports.json) includes 6,154 large, medium and scheduled small airports in 237 countries and territories. It uses public-domain [OurAirports CSVs](https://ourairports.com/data/). Manual search includes sites without airline service or with incomplete runway data. Automatic sampling requires scheduled service and a paved runway of at least 1,800 m for the A320 or 2,400 m for the 777. It targets 100–5,600 km and 100–13,000 km respectively, with nearest-airport fallback if sampling fails. Parallel approach scenarios require matching L/R runway designations on paved runways at least 1,800 m long. Warnings flag manual selections outside the sampling criteria. These design filters do not establish current airline routes, airport availability or aircraft suitability.

The weather is synthetic. Automatic draws exclude snow if either endpoint is within 30° of the equator and apply a 12 °C floor inside 24° for nonsnow presets. This rough screen omits season, elevation, local climate and live observations. Weather scales grip in surface and rollout simulations, headwind changes rollout speed, and visibility limits surface conflict detection. The other fields describe the planned environment. Airborne traffic and display readouts use their existing simplified models. The older departure preset retains three checked departure sites, limited local weather and HST settings. Worldwide captures use UTC, the selected aircraft and the planned airport for the active phase. They cover an observation window, not a full airline route.

For an optional catalogue refresh, download airports.csv, countries.csv and runways.csv from the [OurAirports data page](https://ourairports.com/data/) into one folder. Run `python -m aerotwin.scenarios.import_airports PATH_TO_FOLDER` and relaunch Studio. The importer records source URLs and SHA-256 hashes. Browsing and generating plans work offline. Recording uses TerraSync by default.

### Accident and multi-aircraft replays

Use **Find a simulated outcome**, pick an aircraft count and press **Show example**. **Next match** cycles through precomputed results. First use builds a local index keyed to the collection and motion code. The default bank has [3,500 supported examples](../catalog/encounter-coverage.json) covering all four Traffic and separation profiles, Runway occupancy conflict, Uneven braking response and Wingtip clearance alert. Other profiles keep their existing capabilities.

- Try **Accident with all 4 responses** and expand the comparison. Runway events #15 reaches the synthetic boundary with every available response. Early braking changes the impact speed. This comparison covers only the four modeled choices.
- Try **Multi-aircraft collision** with **3 aircraft**. A collision involves the first contacting pair. The third aircraft has its own controller and may remain clear. In **Traffic and separation #5**, set all three responses to **Early** to see a successful recovery with the same initial positions and velocities. Restore automatic responses to compare.
- **Play** starts at the beginning, then pauses and resumes. Drag the slider or select a timestamp to inspect the nearest sample. The overhead view, individual chase projections and readouts share one clock. Save the plan to retain participant settings. A new variation returns to automatic responses.
- **All aircraft CSV** exports one row per aircraft per timestamp. **Replay JSON** includes the plan, scene, controller settings, events, samples and result. Use a fresh path to export all supported base cases with automatic responses.

```powershell
python -m aerotwin.studio --export-encounters runs/my-encounters.zip
```

The ZIP contains manifest.json and one encounter.json and telemetry.csv per plan ID. The local Python model and browser canvas use the existing environment without added packages. Coordinates are relative east, north and up in metres, velocities in m/s and response is 1 when active. Time starts at the first cue, offset by scene.onset_ms from the planned window. Samples are 200 ms apart with a final interpolated contact sample timed to milliseconds. The nominal horizon is 40 s, extended in 5 s steps where more initial separation is needed. The planned cue ending and the outcome filter never determine the motion.

**Model limits**. These are fictional short experiments with illustrative projections. They do not run FlightGear or model a complete flight, aircraft systems, structural damage, injuries or events after impact. Local geometry is independent of airport layouts. Occupancy conflicts use surface motion even for approach plans. Airport, hour, visibility and narrative stages generally provide context. Weather scales surface grip, headwind affects rollout speed, and selected traffic profiles add a track gap or height bias. Each controller predicts conflicts within 15 s and can brake or change vertical rate. Automatic response delays are seeded and depend on intensity. Early, Delayed and Unavailable respectively respond after 0.4 s, after 14 s or never. These synthetic settings have no operational or statistical calibration.

| Experiment | Outcome rules |
| --- | --- |
| Traffic | The first pair of overlapping ellipsoidal envelopes ends the run as a multi-aircraft collision. Horizontal and vertical radii are 18 and 6 m for the A320, 32 and 9 m for the 777. Pair clearance scales the vertical axis by the ratio of summed horizontal to summed vertical radii, then subtracts the summed horizontal radii. Airborne clearance below 110 m means near miss, below 240 m partial recovery, otherwise successful recovery. Surface limits are 26 and 60 m. |
| Uneven braking | The forward boundary is 820–1,650 m away. Contact at 14 m/s or faster is classified as accident and slower contact as aircraft damage. A moving aircraft at timeout is unresolved. A stop with less than 120 m left is partial recovery, otherwise successful recovery. |

### Plan collection

The [coverage manifest](../catalog/scenario-coverage.json) records the default seed, per-category counts and content hashes. Duplicate detection uses event type, phase, cue progression, secondary observation and sequence, outcome, intensity, side and the three stage durations. It excludes the aircraft, start time, airport pair, weather, background traffic, seed and ID. The manifest also counts combinations after removing durations. These checks measure parameter diversity. Near neighbors can still exist. The hand-authored profiles and phase restrictions are in [profiles.py](../aerotwin/scenarios/profiles.py).

Studio stores the first collection in `runs/studio/collection-world/`. When source files move or inputs change, Studio automatically builds a separate `collection-<hash>/` folder. Saved plans and recordings stay in place.

For a custom collection from an older layout, read the seed from its `manifest.json` and rebuild in a fresh folder using that seed. Run the following commands from the repository root with the [Python environment](#reproduction) active.

```powershell
python -m aerotwin.scenarios.scenario_bank --output runs/my-plans --seed 42
python -m aerotwin.studio --collection runs/my-plans
# In another terminal, export all supported readouts using an existing verified recording
python -m aerotwin.studio --collection runs/my-plans --export-readouts runs/A320-startup runs/my-readouts.zip
```

The readout archive contains 1,500 CSVs plus a manifest identifying the reference flight, plan numbers, hashes and quality metrics. All use one reference trajectory. The display projection does not apply worldwide weather, airports or traffic. A clean checkout can create and browse plans without a recorded flight. Reproducing the readouts needs a verified local departure.

## Original flight and replay tools

Open [launchers/](../launchers/) for the five batch and incident shortcuts. The manual FlightGear launcher and Scenario Studio are in the repository root. Run Python commands from that root with the virtual environment active.

Double-click **Record Rare Event.cmd** to generate and record one new randomized A320 departure in FlightGear. **Run Incident.cmd** remains the fixed reference flight. Close other FlightGear sessions before recording.

Open **Rare Events.cmd** to browse the latest scenario batch. Switch to **Evidence library** to filter reports and see which topics occur together. Choose **Air data** to explore the two speed-disagreement effects. **Scenario lab** shows the retrieved sources, timeline, actual batch readouts and download links. Only a profile with a recorded replay offers the four-view button.

Double-click **Generate Rare Events.cmd** for a new batch of 2,000 fictional variants using a new recorded seed and the latest completed flight. On first use with no batch, Rare Events.cmd also creates one. Without a completed capture it produces plans only. Run **Run Incident.cmd** once for a reference, then generate a new batch. Raw runs, CSV archives and dashboards stay local under runs. Use the existing Python setup for both launchers.

```powershell
# Generate a reproducible batch using a specific local reference
python -m aerotwin.rare --new --batch runs/trial --seed 19 --count 2000 --reference runs/A320-startup
# Record one additional eligible plan with four cameras and rebuild the dashboard
python -m aerotwin.rare --batch runs/trial --render 1
# Generate a batch restricted to one effect
python -m aerotwin.rare --new --mode intermittent --count 500
```

Choose `all`, `split`, `intermittent` or `outage` with --mode. Counts range from 1 to 10,000 per batch. Use --no-open for unattended work. Each new batch needs a fresh folder. Reopening an existing batch rechecks its generator and evidence hashes. If the catalogue or generator has changed, use the saved Rare.html for inspection and generate a new batch for further simulation. Charts round values to 0.01 m/s for presentation. CSVs retain six decimal places.

Double-click **[aerotwin/web/index.html](../aerotwin/web/index.html)** to browse the library on its own in a browser, even without Python or FlightGear. This standalone file is also suitable for static web hosting. No site has been published.

Open **Incidents.cmd** on this Windows machine to browse the seven linked official reports and the latest verified cockpit replay. Search by place, event, aircraft or report ID. The library works offline. Opening an agency page uses the internet. No reports, images, logs or aircraft packages are uploaded.

**Run Incident.cmd** starts a fresh FlightGear experiment. Close other FlightGear sessions first. The aircraft stays still during startup and instrument self-test, which together can take over a minute. Keep the cockpit view unchanged. The A320 then accelerates automatically, lifts off and climbs. Recording begins before automatic aircraft startup. After setup the simulator records 68 seconds of runway roll and climb. The experiment closes its own FlightGear process and opens a verified, self-contained HTML replay in the default browser. Playback starts automatically unless the browser requests reduced motion. Choose **Jump to liftoff** to go to the first sample without main gear contact. The viewer also shows distance from the first recorded motion sample, height above ground, original frames, a magnified speed tape and both display inputs. You can replay at 1×, 2× or 4×. Use **See related reports** for the two conceptual references. Each attempt gets a new directory under runs. Failed attempts keep their diagnostic files. Incidents.cmd selects the latest completed four-view departure by telemetry modification time. Previously saved single-view replays remain accessible in their own HTML files.

**FlightGear.cmd** opens the stock A320-200 in four views for manual use. `FlightGear.cmd Single` keeps the single pilot camera. `FlightGear.cmd Boeing` selects the Boeing 777-300ER. Both commercial aircraft are installed separately. Only the A320 has a scripted FlightGear departure.

## Randomized departures

New batches use independent seeded streams for origin, planned destination, start hour, surface visibility, headwind and background aircraft count. The current three effects modify display information only. None requires a particular environment. The catalog in [conditions.py](../aerotwin/scenarios/conditions.py) must explicitly support each mode and can lock any dependent fields before sampling. For instance a visibility-dependent mode would fix visibility. These distributions provide synthetic test coverage without estimating airline frequencies.

| Field | Options |
| --- | --- |
| Departure | PHNL 08R, PHKO 35 or PHTO 08 from the bundled local scenery |
| Planned destination | PHNL, PHKO, PHTO, PHOG or PHLI, excluding the origin |
| Local start hour | 07, 09, 12, 15, 17, 19 or 21 HST on 15 June 2025, converted to UTC |
| Weather | Visibility of 12, 18, 26 or 40 km and nominal headwind of 0 through 4 m/s. No crosswind, precipitation or live weather sampling |
| Background aircraft | Zero, one or two visual A320 models moving on scripted tracks. No traffic conflicts, avoidance, radio or ATC simulation |

The context in plans.jsonl is a request for a future FlightGear render. The fast CSV model always uses one actual source flight. Its simulation.json identifies the source. The dashboard distinguishes pending conditions from recorded departures. Use Jump to recording to compare completed flights. To record a specific split profile, run `python -m aerotwin.rare --batch runs/trial --render 1 --number 4` with the one-based plan number shown above its conditions. Existing v1 batches retain their original fixed scene.

Each full run checks the start position and direction relative to the runway, surface wind, visibility, UTC hour, camera motion and registered background tracks. See info.json for simulator readbacks, scenario.json for planned values and summary.json for verified metrics. The clock advances during loading. The destination is passed to the route manager, which can clear it during startup. Only the planned endpoint is guaranteed. The experiment ends in climb. No arrival or navigation to that destination is modeled.

FlightGear 2024.1.8 supplies the scenery thresholds and default A320 background model by Brett Harrison. The installed fgdata package includes GPL v2 terms in COPYING. [Asset hashes](../aerotwin/config/scene-pins.json) cover the three threshold files, the default model, texture and lighting definitions. No assets are redistributed. The background script [traffic.nas](../aerotwin/flightgear/traffic.nas) uses FlightGear visual models offset laterally by 3,100 and 4,600 m from the runway axis at fixed 1,950 and 2,600 m elevations, moving at 119 and 127 m/s. The raw track property suffixes lat and lon are degrees, ms is integer elapsed time and registered is a flag. These are scene diagnostics. Registration and movement do not guarantee visibility in camera frames. Background objects have no physical interaction with the JSBSim aircraft. No new software dependency is required.

## Public rare-event evidence

The [offline index](../catalog/reports.jsonl) stores occurrence dates, aircraft models, source links and coarse tags. See [coverage](../catalog/coverage.json) for counts, topic pairs, phases, cues and per-page hashes. Run `python -m aerotwin.scenarios.evidence --fetch` as a separate internet collection step to refresh from the [AAIB catalogue](https://www.gov.uk/aaib-reports). Run `python -m aerotwin.scenarios.evidence` to rebuild from the ignored runs/sources cache. The checked-in snapshot needs no download. Uses the existing pinned Python environment and standard library.

Contains public sector information licensed under the [Open Government Licence v3.0](https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/). Source is UK AAIB via GOV.UK, subject to [GOV.UK terms](https://www.gov.uk/help/terms-conditions). Only factual metadata and computed labels are retained in Git. The licence excludes third-party and personal rights. No PDFs, logos or narrative text are redistributed. The separately attributed ATSB and NTSB links use the existing manual review in [library.json](../catalog/library.json).

Selection requires the commercial fixed-wing facet and a recognized Airbus or Boeing airliner model in the aircraft type. Multi-aircraft reports can match several models. One link counts once. A bulletin and a final report may describe the same event. Some reports cover several flights. Regular expressions in [evidence.py](../aerotwin/scenarios/evidence.py) tag mentions in descriptions and indexed body text. These can include negations or references to other phases. A missing tag means unknown. Curated links use explicit manual tags. The counts have no flight-exposure denominator.

## Scenario decisions

The local generator ranks reviewed evidence from the A318 through A321 family. It scores four points for a primary symptom, two for a departure mention and one for A320. Each decision needs two agencies, at least one departure mention and all required cues. A sustained split needs disagreement and temporary evidence. Repeated excursions require two temporary references. The display interruption requires loss of displayed information. Reference-speed loss and broader instrument loss support a general information-availability test only. No report establishes a specific two-pulse shape or two readout outages.

This is retrieval with a deterministic scenario grammar. There is no language model or remote inference. New bulk tags cannot authorize new simulator effects without reviewed entries in [generator.py](../aerotwin/scenarios/generator.py). Each batch records the retrieved links, abstractions, ranking, category, synthetic timeline, source index and plan hashes. The timing, severity and channel random streams are named and seeded separately. Modes rotate evenly. Identical parameter tuples are discarded. Variants can be similar and share the same underlying flight. No learned event frequencies, physical fault diagnoses or calibrated magnitudes are claimed.

## Display model and queue

The --render option launches FlightGear. Close other FlightGear windows first. Each rerun skips verified completed split profiles and starts up to the given number of additional departures. Failed recordings stay available for inspection. Runs use the same four views, aircraft, physics and startup as the original experiment. Only the upward left-side split supports rendering. Keep an eye on disk usage before requesting many full flights.

The fast path verifies the reference capture and uses both pre-adapter speed inputs at their native update times. It computes scalar displayed speeds without feeding them back into physics. The roll clock runs to 68 s. Onset is 35 to 42.5 s, ramps or pulse windows last 4 to 8 s, the central interval lasts 5 to 11 s and the last change ends by 61 s. The split rises linearly by 20 to 30 m/s, holds and falls. Intermittent profiles use two signed triangular excursions on one side with first peak magnitude 6 to 18 m/s and second peak 65% of the first. Each interruption removes one channel for two windows. These are deliberately visible synthetic stress ranges.

Each observations.zip contains CSV sequences with integer sample and channel update times in ms relative to the roll trigger, two readouts in m/s and validity bits. Modeled unavailability is blank with validity zero. There is no interpolation. Per-sequence quality and plan IDs remain in labels.json. See simulation.json for model, assumptions, units, fidelity and digests. All sequences from one reference share its trajectory. Keep them in one evaluation partition to avoid leakage. The original cockpit video and sensors describe only their actual flight.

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

[recorder.nas](../aerotwin/flightgear/recorder.nas) enumerates scalar fields under selected aircraft, avionics, controls, environment and physics branches. See its atRoots list. It resamples on a 0.5-second simulator timer and periodically discovers new paths. It skips account and server settings, the data-link configuration and recursive aliases. Numeric fields keep their model units. Some generic control fields have no physical A320 switch. Some switches, module-internal values, momentary changes between samples and on-screen markings are unavailable. Empty cells can mean missing values or empty strings. No absent observations are filled with estimates. The journal uses measured changes, model-specific flags and known fictional phase boundaries. The cockpit gear lever and the three position readings are checked separately.

## Virtual cockpit sensors

Open Incidents.cmd and scroll to **Cockpit sensors**. Select a point on any plot to seek. Each completed report produces sensors.csv and sensor-info.json using the existing property samples. The CSV contains only measured or derived signals, interval and validity information. Replay annotations, identifiers, model parameters and control positions stay separate. The simulated signals are for offline analysis only.

[The configuration](../aerotwin/config/sensor_config.json) uses an assumed rigid centre pedestal mount, 16.2 m forward, 0 m right and 0.10 m down from the installed add-on's JSBSim EYEPOINT structural datum. The model's FDE/Config/a320-metrics.xml places that datum at structural zero. The offset is a design choice based on the approximate forward position of the virtual cockpit. No physical survey was performed. The default right-handed sensor axes match body forward, right and down. The matrix maps body components into the sensor frame.

| Stream | Source and processing | Interpretation |
|---|---|---|
| Six-axis IMU | JSBSim accelerations/a-pilot-* in ft/s², converted by 0.3048. Translate specific force to the mount using angular acceleration crossed with the offset plus angular velocity crossed with the centripetal velocity. Rotate into sensor axes. | Specific force in m/s² already includes support force. Level and stationary gives about −9.8 m/s² down-axis reading. Gyro axes use inertial body rates in rad/s. |
| Barometer | A320 pressurization cabinpsi and ambientpsi × 6894.757293168 Pa/psi. Nonpositive values are missing. Optional first-order lag uses actual sample spacing and restarts after gaps. Default lag is zero. | Cabin and ambient pressure in Pa. Differential is cabin minus ambient. The chart converts absolute pressures to hPa. This is a shared cabin model. |
| Air data | The model's three pitot and static inputs in inHg × 3386.389 Pa/inHg, three angle-of-attack inputs in radians, calibrated airspeeds and both displayed inputs converted from knots to m/s. | Air-data channels share the simulator. Agreement is useful for this scripted discrepancy but does not prove independent sensor accuracy. |
| Power | A320 electrical buses AC 1, AC 2, DC 1, DC 2 and AC essential in V. | Modeled voltage only. Sampling misses brief electrical transients. |
| Navigation telemetry | Position, altitude, attitude, heading, ground speed and vertical speed. | Radians, m and m/s. This is a simulator reference without a receiver or satellite error model. |

The [JSBSim auxiliary model](https://github.com/JSBSim-Team/jsbsim/blob/master/src/models/FGAuxiliary.cpp) describes the reference-point acceleration. In this recording the three inertial angular derivative fields were stuck at zero. Following the [JSBSim acceleration relation](https://github.com/JSBSim-Team/jsbsim/blob/master/src/models/FGAccelerations.cpp), the implementation uses the Earth-relative rate derivative minus the inertial angular rate crossed with the planetary rotation expressed in body axes. It checks the reference against total body force divided by mass and the CG-to-datum arm. A maximum per-axis difference above 0.25 m/s² stops the export. This is an internal consistency threshold, not physical calibration.

All streams are uncalibrated F1 derivatives at the native property cadence. No random noise, bias, drift, extra timing or fabricated readings are added. Charts connect adjacent values for visual inspection. Low-rate motion is available, high-frequency vibration and acoustic analysis are unsupported. For the current scenario the primary comparison is the spread between air-data channels versus the disagreement between the display inputs. Local brightness, structural vibration, acoustic and independent receiver models remain future work.

## Cameras and terrain

Terrain is enabled by default. FlightGear uses the installed scenery and [shared TerraSync cache](setup.md#record-your-first-flight). Downloads are enabled by default. Use `--no-scenery` for a local-only run. The replay shows the terrain setting read from FlightGear at the beginning and end of acquisition. It cannot change the scenery already in the images.

The A320 uses [views.xml](../aerotwin/flightgear/views.xml) in both launchers. One FlightGear camera group renders four 800 × 450 viewports in a single 1600 × 900 window. This uses one simulation and one composite capture per timestamp. Click any tile to expand it, then click again to restore the grid. The camera buttons preserve the replay clock and the fullscreen button expands the monitor. In the live window leave the camera controls, window dimensions and master pilot view unchanged. These views are configured for the installed A320. The Boeing manual launcher retains its own single camera.

| Replay position | Camera | Offset x, y, z (m) | Heading, pitch (°) | Vertical field of view (°) |
|---|---|---|---|---|
| Upper left | Exterior chase | 27, 16, 61 | 35, −16 | 33 |
| Upper right | Full cockpit | 0, 0.13, 0.44 | 0, −19 | 78 |
| Lower left | Left window | −2.1, 0, 0 | 83, −14 | 51 |
| Lower right | Right window | 2.1, 0, 0 | −83, −14 | 51 |

Offsets are relative to the centred, level master camera and use the renderer's right, up and aft axes. Positive heading looks left. Both side cameras sit just outside the fuselage at cockpit height. This removes the interior from those images and shifts their perspective outboard relative to the seats. Their optics and physical mounting are uncalibrated. Full cockpit includes both sides of the panel, pedestal and overhead. The inset is enlarged from this wide view and has limited instrument detail.

## Evidence and assumptions

[library.json](../catalog/library.json) is a curated index with original summaries, local times where reported and links to the online findings. Each entry walks from the earliest relevant reported context to the outcome and investigation findings. The source reports remain with the [ATSB](https://www.atsb.gov.au/investigations) and [NTSB](https://www.ntsb.gov/investigations/Pages/investigations.aspx). Refer to the agencies’ terms for further use. These are selected cases with no denominator. No historical gap is filled with invented observations.

The [Perth A320 air-data investigation](https://www.atsb.gov.au/investigations/ao-2015-107) describes transient disagreements. The [Boeing 777 inertial-data investigation](https://www.atsb.gov.au/investigations/200503722) describes conflicting indications. Only these broad themes carry into [scenario.json](../aerotwin/config/scenario.json). The assistant proposed a simulated departure, the left channel, 24 m/s peak and the five intervals. The local run has no inference dependency. No model has access to simulator commands. The compiler accepts only bounded integer parameters for the fixed template. The experiment does not reproduce a specific accident, a physical probe failure, warning logic, crew actions or a complete flight.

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
python -m aerotwin.review
python -m aerotwin.lab --simulate --no-open
python -m aerotwin.lab --no-open
```

`python -m aerotwin.review` rebuilds `aerotwin/web/index.html` from `catalog/library.json` and `aerotwin/web/viewer.html.in` with only the investigation library. `python -m aerotwin.review runs/<directory>` rechecks a recording and builds the combined report inside its folder. Camera tests require actual captures and skip in a clean checkout until a run is available. See [implementation status](implementation-status.md).

## Dependencies and rights

- [FlightGear 2024.1.8](https://download.flightgear.org/release-2024.1/) is GPL software. Use the Windows x64 application files in `%LOCALAPPDATA%\FlightGear-Basic\gpu` with the matching data in `fgdata_2024_1`. The GPU installation uses the Windows graphics runtime and user-approved proprietary NVIDIA driver. This exception applies to FlightGear only. The incident launcher requires this GPU installation.
- Install the [2024 FGAddon packages](https://mirrors.ibiblio.org/flightgear/ftp/Aircraft-2024/) in the same base directory under Aircraft. Both contain GPL v2 license texts. A320-family revision 20376, aircraft version 2508, ZIP SHA-256 `173135d658b5c8c612a486aefc40d4932a4bd6cd7000315227c659b7da7befe6`. Boeing 777 revision 21707, ZIP SHA-256 `d18a3ca74534e1d80c27bdc12fc3e5e27d2f797276caa52a76acacadc136b71e`. These digests pin the tested packages. Retain their original notices. The README includes a single illustrative FlightGear frame. The simulator packages and recording archives stay outside Git.
- The Python imageio-ffmpeg wrapper 0.6.0 uses BSD-2-Clause terms. Its tested Windows wheel contains FFmpeg 7.1 with the GPLv3 build options. The movie encoder uses CPU libx264, CRF 16, four threads and no B-frames. FFmpeg decodes the result and checks every presentation timestamp at millisecond resolution. The replay can hold a still frame for several seconds. The image sequence has a variable cadence and no audio.
- Studio's window capture uses windows-capture (MIT), OpenCV via opencv-python (Apache 2.0) and NumPy (BSD and bundled permissive components). Windows Graphics Capture and the existing NVIDIA driver come from the host. See [dependencies and checks](live-capture.md).
- CPython is PSF licensed. Pillow (MIT-CMU) handles JPEG validation and image comparisons. pytest, pluggy, iniconfig and Ruff use MIT terms. Packaging uses Apache-2.0 or BSD-2-Clause. Colorama and Pygments use BSD terms. [Version pins](../requirements.txt) cover the tested Python environment. The viewer uses local HTML, CSS and JavaScript with no remote resources.

## Recording contract for the original departure tools

For Studio captures see [the current capture contract](live-capture.md).

FlightGear's internal JSBSim is the sole physics engine. A separate experiment/A320-family copy receives a Nasal display adapter in PFD.nas and suppresses four setup popup calls in acconfig.nas. The adapter changes the left primary display speed input after the display management computer. Original source readings, right display and controls are not written by the adapter. A second, separate script in [departure.nas](../aerotwin/flightgear/departure.nas) drives bounded model inputs on a simulator timer after the aircraft add-on completes startup. It uses simulated motion and unaffected airspeed feedback. It never sets aircraft position, speed or attitude. The display offset has no connection to this feedback. The fixed reference test uses bundled PHNL 08R scenery with a zero wind request, the model’s takeoff preset and a 25-second delay from the after-start hook. The first display update with both channels present and at least 5 kt of ground speed establishes the roll epoch. The scenario clock uses integer milliseconds from FlightGear elapsed time. Only the generator samples random values. Weather, startup and frame scheduling can affect readings between runs.

FlightGear's built-in HTTP interface is bound to 127.0.0.1 on a temporary port. The original recorder reads the property tree and framebuffer. Studio reads simulator properties and uses a separate window capture stream. Other local applications could access this interface while FlightGear runs. Use a trusted local machine. Online weather, multiplayer, AI traffic and telemetry services remain disabled. Pass `--no-scenery` to disable TerraSync downloads. The simulator is closed by process termination after capture. Save and reset behaviour is untested.

* samples.jsonl contains raw callback properties. left/right-raw and left/right-shown are input speeds before and after the display adapter in knots. gs is ground speed in knots and agl is simulator height above ground in feet. now, epoch and the two channel timestamps are milliseconds. Latitude and longitude use degrees in the raw logs. Pitch is positive nose up and roll positive right wing down, both in degrees. wow is the simulator gear[1] contact flag. The verifier exports telemetry.csv in m/s, metres, radians and ms. East and north are a local spherical projection from the first recorded sample with a 6,371,000 m Earth radius. The distance readout is horizontal displacement. Height above ground measures the aircraft reference point, so it is positive even on the runway. The 5 m/s split threshold is illustrative.
* startup.jsonl and frames.jsonl index actual 1600 × 900 JPEGs with SHA-256, bounding property observations and host Unix nanoseconds around the request. The copied views.xml and its SHA-256 in provenance.json identify the layout. Each of the four views shares the capture bracket. Asynchronous frame requests are at least 215 simulated ms apart. Actual spacing depends on load. Four views can reduce the recorded image rate to around one frame per second. Time brackets describe property samples around acquisition, not a calibrated exposure time. The speed tape stops scrolling below 30 kt. No value is inferred from pixels.
* Verification requires fresh inputs, a low-speed start, liftoff before divergence, sustained flight, more than 3 km of eastward travel, final height over 150 m, consistency between speed and position, monotonic telemetry with no gaps over one second, correct offset and recovery, departure frame brackets no wider than two seconds, image coverage of all phases with no interval over three seconds between capture starts and visible changes in each camera during the split and after recovery. Startup acquisition has separate limits of five seconds per bracket and six seconds between requests, including handover to the roll. Each frame is checked for blank or duplicate tiles. The median change metric compares each downsampled luminance tile with its initial tile. The verifier checks the layout digest, recorded camera names and terrain state. Display recovery is checked numerically because the speed tape continues moving. Runway drift is approximated by north displacement on the nearly eastbound strip, with a test limit of 18 m. These are software regression limits only. This is an uncalibrated F1 experiment. It stops during climb after the display readings agree again. There is no landing or navigation model validation.
* args.json, info.json, provenance.json, scenario.json and summary.json describe the local run. Treat the local logs as private. The hashes detect corruption relative to the local manifest. They are not signatures.
