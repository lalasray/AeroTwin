# AeroTwin implementation status

## 2026-12-18 | Four synchronized A320 cameras

The A320 launchers now enable local terrain and share a four-camera layout. The simulator combines chase, wide cockpit, left and right views into one 1600 × 900 framebuffer. Each tile is 800 × 450. One FlightGear process runs the flight. The browser can focus a tile without switching the simulator's master view. The manual Boeing launcher retains the single view.

The first camera test exposed a headset and pillars in the side windows. A later test hid the headset but still showed cockpit trim. Both probes were excluded from replay selection. The revised cameras sit outside the fuselage at cockpit height. They are intentionally displaced from the seats. The renderer configuration and coordinate conventions are in [the camera notes](../README.md#cameras-and-terrain).

### Verified four-view run

- `runs/A320-20261218T164011Z` recorded 203 samples and 67 four-camera frames over 68 simulated seconds on the RTX 4090 Laptop GPU. Start and end readbacks confirmed terrain and all four camera names. The widest acquisition bracket was 1,584 ms. The longest telemetry interval was 908 ms. Liftoff occurred at 25.417 s and height above ground reached 670 m by the end.
- Inspected the 92 ms runway image and 35,025 ms climb image. Both side views showed the surroundings without the cabin. Firefox checks confirmed all four expanded viewport positions, grid restoration and unchanged playback time. All 19 pytest cases passed, including checks for altered camera configuration, missing views, disabled terrain and static imagery. Ruff lint and formatting passed. Manual launcher installation checks passed for A320, Single and Boeing. The live run used the automated A320 launcher.

### Four-view limits

The replay contains local scenery only. Weather and scenery downloads are disabled. The camera geometry is uncalibrated. The four views have a shared simulator time bracket and variable frame rate. The expanded view uses the original tile resolution. Very small instrument markings can be unreadable. Use the recorded display inputs for numeric comparisons. Motion and contrast checks cannot identify every scene or occlusion. Other airports, manual camera changes, window resizing and other airframe camera layouts remain unverified.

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
- Ruff lint and formatting passed. Eleven pytest checks passed with local evidence, including detection of corrupt or missing images, a gap in the image sequence, truncated telemetry and duplicate time. Five checks require a completed capture. See the [reproduction commands](../README.md#reproduction). Raw data and logs stay under the ignored runs directory.

### Limits and pending checks

- F1. The offset is inserted at the left display input. No physical air-data probe model, alerts, independent instrument decoding or airborne dynamics were validated. The evidence only supports a transient display discrepancy. Timing and amplitude are fictional choices.
- FlightGear logged that it could not save the initial flight dynamics state. Nasal also reported listeners on the route manager's departure and destination runway properties. This test uses neither reset nor routing. Reset, navigation, cross-machine timing and other aircraft versions remain unverified.
- Frame brackets are measured acquisition intervals. Sub-frame synchronization, higher frame rates and additional sensor channels are unverified. The replay is for visual inspection only. The recorder exposes no observations to an agent.
- The investigation library is a selected collection, without prevalence estimates or automatic updates. No site was published. No live LLM is used. Generation of additional validated profiles remains outside this increment.
