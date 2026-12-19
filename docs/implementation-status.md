# AeroTwin implementation status

## 2026-12-19 | Live encounter and instrument capture

[Current coverage](../catalog/live-coverage.json) supersedes the earlier baseline counts. All 34,000 designs select an adapter. The 15,538 former cue-only designs now select 13,538 experimental instrument channels or 2,000 scenery-object experiments. The instrument channels use synthetic stimuli and are separate from native readings. A single in-simulator test on the 777 exercised all 32 secondary instrument equations with test inputs. Its output is excluded from the recordings. The coverage totals describe plans. They are not counts of simulated flights.

The five local PHNL recordings below passed export and archive checks with FlightGear 2024.1.8 on the RTX 4090. All have four views, full sampled property streams, timelines, and motion and pressure outputs. Frame rate is measured during the event in simulated seconds. The first two samples used an earlier recording rate limit. See the [capture contract](live-capture.md) for clocks, limitations and sensor provenance.

| Local run | Scenario | Frames including startup | Event fps | Valid motion IMU rows |
| --- | --- | ---: | ---: | ---: |
| live-777-01 | 777, three aircraft, partial recovery | 1,331 | 18.05 | 1,244 |
| live-airbus-01 | A320 JSBSim departure, intermittent airspeed disagreement | 3,089 | 28.52 | 2,032 |
| live-thermal-01 | 777, experimental battery temperature | 1,247 | 39.81 | 830 |
| live-object-02 | 777, parked pushback vehicle | 1,492 | 39.91 | 830 |
| live-contact-01 | 777, three aircraft, B and C reach modeled contact | 1,685 | 38.77 | 967 |

The A320 check found 372 affected frames and preserved its original sensor export. The two live encounters agreed with the reference controller states, terminal times, contact pairs and trajectories. The contact experiment ended 24.441 seconds after the trigger. It did not simulate physical damage. The first vehicle test was excluded after visual inspection showed a mismatch between airport and terrain elevations. The replacement uses the local terrain height. Its chase and right-window views show the vehicle. Minimum origin-to-origin slant range was 23.37 m.

All 76 tests, Ruff checks, JavaScript syntax and Firefox scenario selection checks passed. Remaining limitations include scripted motion outside native departures and interactive encounters, simplified encounter physics, synthetic secondary channels, one cockpit per run, missing native 777 cabin pressure, and host-dependent capture latency. Most combinations of aircraft, scenery, event and weather have not been flown.

## 2026-12-19 | FlightGear capture from custom plans (earlier version)

The [capture coverage report](../catalog/flightgear-captures.json) separates compiled plan types from the two FlightGear samples. The new action and Python CLI preserve selected worldwide settings and encounter controls. All 68 profiles compiled for each eligible airliner. The 34,000 base plans include 1,500 A320 display injections, 3,500 scripted encounters, 2,000 weather command cases, 1,229 A320 switch proxies, 10,233 virtual sensor cases and 15,538 baseline-only cases. The latter have no implemented physical event. These numbers do not imply 34,000 completed recordings.

Two local samples used FlightGear 2024.1.8 on the RTX 4090 with the PHNL 08L scenery. The 777 three-aircraft encounter used the computed track and the two registered visual models. The A320 departure used JSBSim with a custom right-side intermittent speed indication. The other aircraft in both runs have no separate cockpit recording. A separate FlightGear launch verified that TerraSync downloaded the missing KSFO airport mesh and that its checksum matched the scenery index. This download check did not validate a full KSFO recording or the remaining event types. See [capture instructions and data limitations](reference.md#collect-rgb-and-cockpit-data-in-flightgear).

Rejected developmental captures included an incomplete Boeing exterior, an unverified traffic altitude binding, and a flat display offset where the plan required a triangular waveform. The corresponding output folders have rejected.json instead of capture.json. The final recorder checks both PFD channels at their update timestamps, requires coverage of every display episode and rejects incorrect offsets.

Firefox checks covered editing, saving, scope labels and the existing outcome workflow. The server reproduced both custom designs. All 71 automated tests passed along with Ruff, formatting and JavaScript syntax checks.

## 2026-12-19 | Worldwide Studio routes and weather

Rebuilt the [worldwide collection](../catalog/scenario-coverage.json) in runs/studio/collection-world with 34,000 fictional plans. Its 33,820 distinct directional routes use 2,653 airports in 226 countries and territories. The offline selector offers 6,154 airports in 237 countries and territories from [OurAirports](https://ourairports.com/data/). All 2,000 Traffic and separation plans were checked as a group for coverage of all seven general weather presets. All generated routes passed the internal distance and runway filters. Those filters do not certify route feasibility.

Checked archive integrity and plan IDs for world-plans.zip, world-readouts.zip and world-encounters.zip under runs/studio. The 1,500 readout sequences still share a verified A320 reference. Recomputed [3,500 motion cases](../catalog/encounter-coverage.json) with the new environment settings, including 869 multi-aircraft collisions and 164 single-aircraft accident proxies. Thirty-five rollouts still reach the accident threshold under all four modeled responses. Verified the exported timestamps, actor order and terminal geometry across 1,306,962 track rows. The historical counts below describe the earlier local collection.

Firefox checks covered worldwide search by IATA and city, Heathrow to Dubai, 23 UTC, fog, 75 m visibility, signed wind, temperature, variation, save and reload, switching to a checked FlightGear preset and back, and the existing encounter workflow. Verified the running server passes the selected visibility to surface detection. All 65 tests, Ruff and JavaScript syntax checks passed. No new FlightGear recording was made. See [scope and weather controls](reference.md#worldwide-routes-and-weather).

## 2026-12-19 | Accident outcomes and interacting airliners

Scenario Studio now computes [3,500 local encounters](../catalog/encounter-coverage.json) for a subset of the original 34,000 plans. Of these, 500 have one aircraft, 1,492 have two and 1,508 have three. The automatic response runs yielded 422 successful recoveries, 950 partial recoveries, 4 unresolved emergencies, 1,086 near misses, 20 damage classifications, 174 single-aircraft accidents and 844 first-pair contacts. A separate comparison across all four response choices retained the accident classification in 22 of the 500 rollouts. These counts describe a deliberately challenging synthetic collection. They cannot estimate accident probabilities or prove that a real accident was inevitable.

The remaining 29,000 plans have no motion or readout adapter. The existing 1,500 display cases and the 500-case subset eligible for FlightGear recording are unchanged. The new local model uses approximate contact envelopes, independent rule-based controllers and a synthetic rollout boundary. It stops at first contact, a stop or the horizon. Browser views are schematic. There is no FlightGear capture for the new branches. See [model assumptions and exports](reference.md#accident-and-multi-aircraft-replays).

Verified the 7,001 members of runs/studio/encounters.zip and checked all 1,309,808 aircraft rows for matching actor order and timestamps across 563,359 sample groups. Checked final contact geometry against the envelope or boundary and initial pair separation. The manifest records the hash of this specific archive. ZIP member timestamps can vary between builds.

Firefox checks covered the two direct links, search by outcome and count, play, pause, resume, response changes, save and reload, and comparison of four rollout responses. The three-aircraft Traffic and separation #5 changes from collision to successful recovery when all responses are Early. Runway events #307 still reaches the boundary under all four choices. All 59 pytest tests, Ruff checks, formatting and JavaScript syntax checks passed.

## 2026-12-19 | Scenario Studio

Generated [the balanced collection](../catalog/scenario-coverage.json) with seed 20261219 under runs/studio/collection. It contains 34,000 distinct fictional plans across all 17 indexed categories. Each has four event types with 500 examples per type. Every category reached 2,000 distinct event signatures excluding start time, aircraft and environment. Ignoring stage durations as well leaves between 982 and 1,888 distinct combinations per category. These are synthetic design counts.

Verified the local runs/studio/plans.zip and runs/studio/readouts.zip archives against the output hashes and IDs. The display model produced 1,500 distinct readout sequences of 366 samples each from the previously verified Hilo flight A320-20261218T173918727221Z. The 549,000 rows share a single trajectory. No new full FlightGear departure was recorded during this increment. The 500 sustained split plans support four-view recording. Other simulated readouts consist of 500 intermittent and 500 outage cases. At this stage the remaining 32,500 cases had plan support only.

Tested Firefox with an isolated profile and a loopback server. The browser loaded a split plan, changed category, retained Boeing 777, landing phase and 3 km visibility while resampling, adjusted onset, saved and reopened an edited plan and retrieved example 2,000. The Windows launcher accepted the command line. Ruff, formatting, JavaScript syntax and 54 pytest tests passed.

Pending work includes independent review of the authored profiles, plausibility checks beyond the current rule set, physical models for the planning categories, full Boeing simulation, and a fresh end-to-end FlightGear recording from the new editor. See [usage and limits](reference.md#scenario-studio).

## 2026-12-18 | Randomized departure conditions

New batches use six named condition streams with catalog locks. In runs/rare-diverse, seed 6 yielded 1,651 distinct condition tuples over 2,000 plans, with 628 PHKO, 695 PHTO and 677 PHNL departures. All 2,000 fast display sequences share the PHKO reference with 393 samples each. The legacy runs/rare-2000 batch still reproduces. See [scene assumptions and asset pins](reference.md#randomized-departures).

- Plan 1 in runs/A320-20261218T173615683890Z recorded PHKO 35 at 15 HST, planned PHTO. Observed 4.00 m/s wind, 18 km visibility and two registered moving background tracks. The four-view recording includes 231 images and 266 snapshots over 135,466 ms. Liftoff at roll time 24,467 ms, peak split 29 m/s, maximum cross-track drift 7.08 m. The initial fixed Honolulu check rejected this capture. Reverification used the selected runway threshold and along-track and cross-track motion.
- Plan 40 in runs/A320-20261218T173918727221Z recorded PHTO 08 at 21 HST, planned PHNL. Observed 1.00 m/s wind, 26 km visibility and one registered moving background track. The four-view recording includes 208 images and 263 snapshots over 135,058 ms. Liftoff at roll time 25,325 ms, peak split 24 m/s and maximum cross-track drift 11.35 m. The original daylight contrast test misclassified dark footage as blank. Inspected the night imagery and reverified with logarithmic luminance for night diagnostics only. The frames remain unmodified.
- Both simulator runs used FlightGear 2024.1.8, JSBSim, local scenery and the approved RTX driver. Both retained an empty route-manager destination. Destinations are plan metadata only. No arrival or traffic interaction was tested. Traffic checks verify registration and movement independent of whether the background aircraft are in frame.
- Ruff and formatting passed. All 47 tests passed, including fixed dependencies, independent sampling, changed conditions, missing traffic and blank night images. Rare Events.cmd reopened the updated batch. Firefox rendered the new conditions card.

Pending gates include other weather and time combinations, crosswinds, full routing, traffic interactions, independent distribution validation and comparison of aircraft visibility in each camera. The demo batch covers two full rendered departures. The conditions on unrendered plans are requests only.

## 2026-12-18 | Offline scenario browser

Ran Rare Events.cmd --no-open on runs/rare-2000. Firefox rendered the scenario timeline, CSV plot, four-view replay link, 1,025-link library and filtered Air data page. Of the 11 Air data links, seven also mention departure and four mention weather. These are text co-mentions. The selected evidence and synthetic timing rules are recorded separately. Ruff and format passed and all 42 tests passed, including the no-recording path, chart payload and label corruption.

Pending gates include other browsers, large-batch memory profiling, independent source validation and learned generation. The local dashboard contains evidence and labels and must stay out of observation pipelines. No data was published.

## 2026-12-18 | Display batch and generated FlightGear departure

Verified the original A320-startup reference and ran 2,000 offline display simulations in runs/rare-2000. Each has 291 recorded input pairs and a unique output digest. ZIP integrity passed. The 582,000 rows share one flight. First sequence reached a 28 m/s offset. The reference and counterfactual clocks are roll-relative. Observations exclude privileged properties.

Rendered the first split plan in runs/A320-20261218T172120538442Z. Terrain and four views passed verification on the RTX 4090. Recorded 133,157 ms, 145 composite images, 256 telemetry samples, 258 sensor snapshots and 8,867 property paths. Maximum sample gap was 667 ms and largest image bracket was 1,266 ms. Liftoff occurred at roll time 25,558 ms. Peak split was 28.0000 m/s, with samples exceeding 5 m/s between 38,633 and 51,408 ms. Recovery passed. Ruff and formatting passed. All 40 tests passed and the three display tests passed again against the generated flight. The modeled split matched the recorded adapter output within 0.005 m/s at the recorded update times.

Pending gates include physical fault models, other departure conditions, rendering intermittent or missing readouts, Boeing generation, repeated batch renders and independent realism evaluation. The fast path produces only F1 speed readouts.

## 2026-12-18 | Retrieval and generation

Ruff and formatting passed. All 37 tests passed. Generated and regenerated runs/rare-2000 with seed 19. There are 667 split profiles, 667 intermittent profiles and 666 outages. Plan digest starts with 4f69f05ab2af. Tests cover agency and symptom gates, seed reproducibility, uniqueness and edited files. This step produced plans only. Calibration, cross-family transfer and validation against independent evidence remain open.

## 2026-12-18 | Rare-event evidence index

Scanned 2,594 UK AAIB commercial fixed-wing report entries via six GOV.UK Search API responses. Selected 1,018 by aircraft type. Combined with five curated ATSB and two NTSB links. The index spans 1969-11-11 through 2025-10-30 by occurrence date. Of 1,025 links, 369 have at least one of 17 topic tags and 656 remain unclassified. Air data occurs on 11 links. Ruff and format passed, 34 pytest tests passed including four new catalogue checks. [Counts and source hashes](../catalog/coverage.json) accompany the factual index.

Pending gates include PDF-only records, independent category audit, cross-agency occurrence matching, broader jurisdictions and robust phase attribution. Canadian TSB and US NTSB bulk downloads returned HTTP 403 during discovery. No worldwide coverage, measured rarity or validation of causes is implied.

## 2026-12-18 | Virtual cockpit sensor export

Reprocessed the verified A320-startup recording with the new [virtual sensors](reference.md#virtual-cockpit-sensors). This uses the existing 262 observed snapshots with median spacing 525 ms and maximum spacing 1,000 ms. No new flight or sensor hardware was used. All future reports also include this export.

The maximum per-axis discrepancy between reference-point specific force and the CG-based consistency check was 0.0254 m/s² or less. At 00:14.475 the model briefly returned zero cabin and ambient pressure. The sensor CSV marks that sample invalid and leaves both pressures and their difference empty. The three air-data outputs agreed during the scripted plateau while the two display inputs differed by 24.00 m/s. Firefox checks covered seeking to this plateau and showing missing pressure. Ruff lint and formatting passed. All 30 pytest checks passed, including stationary and rotated axes, two lever arms, pressure response, missing data and replay alignment. The local 17-file archive passed its integrity check. The panel position, barometer response and mounting axes are simulation assumptions. Calibrated sensor noise, vibration bandwidth and independent physical references remain pending.

## 2026-12-18 | A320 startup, four-view MP4 and property journal

One fictional departure now has a camera timeline from initial unpowered state through recovery, a sample-by-sample text log and a searchable native property history. Each verified run produces a captioned MP4, Markdown, CSVs, an offline replay and provenance files. [Recording details and limitations](reference.md#one-scenario-from-startup-to-recovery) describe the clocks, units, field coverage and dependencies.

### Verified run

- The discovery run checked the FlightGear property families. The first instrumented departure exposed a problem in the earlier simulator driver. It wrote a generic gear flag also driven by the aircraft model. The cockpit lever and all three position readings stayed down. That recording was superseded. The updated driver calls the model's control function once. Checks cover the lever transition, all three positions and their state through the end.
- `runs/A320-startup` used FlightGear 2024.1.8, A320-200-CFM, internal JSBSim and the authorized RTX 4090 Laptop GPU. The first image request was 3,583 ms after simulator time zero. Battery and APU indications changed at video 00:14.475 and both engine running flags were observed at 00:25.250. The aircraft lifted off at 01:32.216. Lever selection occurred at 01:37.991 and all three retracted readings were confirmed at 01:48.025. The fictional discrepancy peaked at 24.00 m/s. The observed display inputs agreed again at the last check. The last detailed motion sample showed 697 m above ground.
- The video spans 134.892 seconds with 172 original four-view captures including 78 before the roll trigger. The widest camera bracket was 800 ms. The maximum interval between camera requests was 4,216 ms at the handover. All encoded timestamps were checked by decoding the H.264 video with FFmpeg. The replay uses 291 motion samples and 262 broad property samples with 8,871 paths including 1,164 control paths. There were 2,117 observed control changes. These include analog changes and generic model fields.
- Firefox seek checks covered battery state in both directions, liftoff and engine running status. Ruff checks and formatting passed. All 26 tests passed with local evidence. The 15-file local archive passed ZIP integrity checks. Recordings remain outside Git.

### Pending checks

This is an F1 display experiment. The add-on performs accelerated setup on the runway. Sampling cannot establish every switch transition, exact frame exposure, cabin indications absent from the property tree or real aircraft timing. Full-frame-rate synchronous video, real-world calibration, landing, save/reset and navigation remain unverified. Earlier FlightGear initial-state and listener warnings still apply.

## 2026-12-18 | Earlier four-camera A320 increment

The A320 launchers now enable local terrain and share a four-camera layout. The simulator combines chase, wide cockpit, left and right views into one 1600 × 900 framebuffer. Each tile is 800 × 450. One FlightGear process runs the flight. The browser can focus a tile without switching the simulator's master view. The manual Boeing launcher retains the single view.

The first camera test exposed a headset and pillars in the side windows. A later test hid the headset but still showed cockpit trim. Both probes were excluded from replay selection. The revised cameras sit outside the fuselage at cockpit height. They are intentionally displaced from the seats. The renderer configuration and coordinate conventions are in [the camera notes](reference.md#cameras-and-terrain).

### Verified four-view run

- `runs/A320-20261218T164011Z` recorded 203 samples and 67 four-camera frames over 68 simulated seconds on the RTX 4090 Laptop GPU. Start and end readbacks confirmed terrain and all four camera names. The widest acquisition bracket was 1,584 ms. The longest telemetry interval was 908 ms. Liftoff occurred at 25.417 s and height above ground reached 670 m by the end.
- Inspected the 92 ms runway image and 35,025 ms climb image. Both side views showed the surroundings without the cabin. Firefox checks confirmed all four expanded viewport positions, grid restoration and unchanged playback time. All 19 pytest cases passed, including checks for altered camera configuration, missing views, disabled terrain and static imagery. Ruff lint and formatting passed. Manual launcher installation checks passed for A320, Single and Boeing. The live run used the automated A320 launcher.

### Four-view limits

The original replay used local scenery with weather and scenery downloads disabled. New recordings enable TerraSync by default. The camera geometry is uncalibrated. The four views have a shared simulator time bracket and variable frame rate. The expanded view uses the original tile resolution. Very small instrument markings can be unreadable. Use the recorded display inputs for numeric comparisons. Motion and contrast checks cannot identify every scene or occlusion. Other airports, manual camera changes, window resizing and other airframe camera layouts remain unverified.

## 2026-12-18 | Earlier moving A320 departure

The default scenario now runs from the runway roll through liftoff and a temporary display discrepancy during climb. The stationary experiment below is historical. Incidents.cmd selects completed departures. The separate FlightGear.cmd launcher remains manual.

### Flight checks

- The initial moving probe exposed a runway excursion. That probe was excluded. The revised model input routine uses heading feedback and a fixed weather request. The verifier now compares position increments with ground speed, bounds runway drift, checks main gear contact and requires sustained airborne movement during the discrepancy. It also checks a windshield region for scene changes.
- FlightGear 2024.1.8 reported JSBSim and the RTX 4090 Laptop GPU. The first verified departure in `runs/departure02` captured 518 telemetry samples and 193 original cockpit frames in 68 simulated seconds. Liftoff occurred at 25.400 s. The aircraft moved 5,424 m east and ended 659 m above ground. Maximum recorded north displacement during the roll was 1.23 m or less. The maximum sample gap was 217 ms and the widest image bracket was 408 ms. The display inputs differed by up to 24.00 m/s before agreeing again.
- The repeat through Run Incident.cmd in `runs/A320-20261218T163000Z` produced 375 samples and 131 frames. Liftoff occurred at 25.484 s. The aircraft moved 5,443 m east and finished 662 m above ground. The largest telemetry gap was 641 ms and the widest frame bracket was 967 ms. The peak split was 24.00 m/s and both inputs agreed again in the last phase. Actual sampling varies with rendering load.
- Ruff lint, format checks and all 15 pytest cases passed with a local flight. Nine require recorded evidence, including tests for fixed position, missing liftoff, lateral drift and a static image sequence with matching checksums.
- Firefox rendered both the roll and airborne cockpit. Checked the liftoff jump, report selection, speed selector and sustained discrepancy button with the recorded flight. The launcher keeps local frames, logs, event configuration, source digests and telemetry outside Git.

### Limits and pending checks

This is an uncalibrated F1 simulator experiment with bounded model inputs. The hardware, air-data probe, aircraft performance, warning logic and control response have no real-world validation. Display inputs and motion come from the add-on and its FlightGear dynamics. Frame delivery is irregular and slower than the live view. No imagery is interpolated. No landing, route following, reset or other aircraft has been tested in this scenario. The initial state save and route listener warnings noted below remain unresolved. No public deployment or live inference is involved.

## 2026-12-18 | Earlier stationary instrument check

This increment follows the reset to the two commercial aircraft launcher. The previous blueprint was consulted from Git history at `48cd036^:docs/blueprint.md`. The scope here is a local reference library and a single start-to-finish stationary display experiment. It makes no claim of completing the earlier milestone programme.

### Passed checks

- Both `FlightGear.cmd --check Airbus` and `FlightGear.cmd --check Boeing` found the installed models. FlightGear reported version 2024.1.8, JSBSim, A320-200-CFM and NVIDIA GeForce RTX 4090 Laptop GPU for the experiment. The original model remains separate from the instrumented copy.
- Reviewed seven online ATSB and NTSB investigations. Each record has its own source link, reported sequence, outcome and findings. The static index contains the curated records only. Inspected the rendered investigation and replay pages in Firefox.
- The initial PNG experiment timed out before full coverage. It is excluded. Switching to JPEG achieved coverage across all five phases. The first verified capture in `runs/probe2` had 361 samples and 39 frames. The longest telemetry gap was 183 ms and the widest frame bracket was 267 ms.
- The repeat in `runs/A320-20261218T161638Z` had 368 samples and 39 frames. The longest telemetry gap was 208 ms and the widest frame bracket was 308 ms. The measured peak split was 24.00 m/s. Samples above 5 m/s ranged from 9,325 to 29,734 ms. The median absolute pixel change in the speed-tape crop was 7.338 on a 0–255 scale during the plateau and 0.000 during recovery.
- Launching `Run Incident.cmd` completed a third recording in `runs/A320-20261218T162001Z`, closed FlightGear and invoked the default browser. It captured 211 samples and 37 frames with a 575 ms maximum sample gap and an 884 ms maximum frame bracket. Peak split was again 24.00 m/s and the tape region returned to baseline. Sampling density varied across runs.
- Ruff lint and formatting passed. Eleven pytest checks passed with local evidence, including detection of corrupt or missing images, a gap in the image sequence, truncated telemetry and duplicate time. Five checks require a completed capture. See the [reproduction commands](reference.md#reproduction). Raw data and logs stay under the ignored runs directory.

### Limits and pending checks

- F1. The offset is inserted at the left display input. No physical air-data probe model, alerts, independent instrument decoding or airborne dynamics were validated. The evidence only supports a transient display discrepancy. Timing and amplitude are fictional choices.
- FlightGear logged that it could not save the initial flight dynamics state. Nasal also reported listeners on the route manager's departure and destination runway properties. This test uses neither reset nor routing. Reset, navigation, cross-machine timing and other aircraft versions remain unverified.
- Frame brackets are measured acquisition intervals. Sub-frame synchronization, higher frame rates and additional sensor channels are unverified. The replay is for visual inspection only. The recorder exposes no observations to an agent.
- The investigation library is a selected collection, without prevalence estimates or automatic updates. No site was published. No live LLM is used. Generation of additional validated profiles remains outside this increment.
