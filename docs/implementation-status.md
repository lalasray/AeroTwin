# AeroTwin implementation status

## 2026-12-18 | Fictional A320 instrument discrepancy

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
