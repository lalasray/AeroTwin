# Implementation status

M0?M5, M7 and M9?M13 have local acceptance evidence. M6 FlightGear qualification is in progress. M8 has public taxonomy evidence and parser tests, with real report ingestion awaiting an approved export. M14 covers an airborne phase profile. M15 is a development snapshot with these limits. The chronology below preserves earlier test counts.

### M10 follow-up | 2026-12-18

Pinned Olmo on Windows CPU produced a validated scenario, two monitoring proposals and no fallbacks. Both experiments replayed with exact dynamics and logged tasks. Compare [raw prompt](olmo-v1.json) with [normalized prompt](olmo-v2.json). Only v2 chose maintain then cross_check. Explanation errors remain. The updated suite passed 33 tests. See [model notes](../models/README.md).

| Milestone | Work items | Acceptance criteria |
|---|---|---|
| M0 — bootstrap | Inspect environment; repo, AGENTS, package lock, licenses registry, doctor; unit test harness | Fresh install core, doctor output, lint and basic test; open-source policy recorded |
| M1 — kernel | Tick clock, typed schemas, config validation, seed tree, fixture backend and orchestrator | Deterministic 30 s fixture run, schedule and gap tests; fixture clearly F0 |
| M2 — aircraft | Probe JSBSim, select approved model, property map, reset, fixed-step dynamics, deterministic baseline controller | Real backend advances finite state, stable defined segment, repeatability report |
| M3 — cockpit sensor core | Frame contract, mount registry, IMU, pressure, noise, calibration config | Stationary, rotation, lever-arm, pressure and delay tests; actual backend streams |
| M4 — storage | Parquet, JSON manifest, labels separation, partial/atomic writer, verification, reader | Complete run passes integrity checks; corrupt/missing file tests fail |
| M5 — event modeling | Capabilities registry, generic disturbance/observation/sensor anomaly adapters, scheduler, outcome taxonomy | Supported test events verified causal; unsupported rejected; baseline unchanged |
| M6 — actual cockpit visuals | Install FlightGear, adapter and local interfaces, verified aircraft model, camera capture and mount metadata | Real cockpit images, pose/clock sync measured, instrument display check; no fake output |
| M7 — new sensor plugins | Vibration proxy, acoustic proxy/audio capture, relative light; additional optional plugins | Forward-model docs, declared fidelity, causal input tests and spectral/calibration tests |
| M8 — public sources | Manifest, NTSB/ASRS import and taxonomy mapper, missingness/coverage, source license review | Fixture parser + approved real export if available; unsupported categories tracked |
| M9 — scenario generation | Stratified statistical generator, catalog compiler, provenance, dedupe, coverage configs | Repeatable scenario set, invalid proposals rejected, no false real rates |
| M10 — local agents | Rule baseline, Olmo local inference, scenario proposal, blind pilot/anomaly agent, action schema | Offline local model demo, fallback tests, blindness tests and full decision log |
| M11 — batch and replay | Worker isolation, quotas, run manifests, reader, deterministic action replay | 10–100 short runs depending on compute, no invisible failures, replay checks |
| M12 — dashboard | Local UI for setup, camera frames, mounts, timeseries, agent logs and truth-mode toggle | Usable playback and batch summaries, all loaded from artifacts, no placeholder claims |
| M13 — evaluation | Feature extraction, group splits, numerical/camera/fusion baselines, metrics | Held-out run evaluation with declared prevalence and confidence limits |
| M14 — optional full flight/more fidelity | Add validated phases/systems/advanced geometry sensor as feasible; improve coupling and calibration | Documented per-phase and per-model acceptance; unsupported items remain explicit |
| M15 — release | Offline demo, docs, data card, license audit, test suite, reproducibility and known limitations | Another machine can follow installation; verified outputs and honest final status |

## M0 | 2026-12-18

Bootstrap verified. Clean venv, editable install, doctor, Ruff and pytest passed. See [test log](M0.log).

## M1 | 2026-12-18

Kernel verified. 30 seconds, 3000 samples, exact deterministic fixture equality and gap rejection. F0 excluded from research. See [test log](M1.log).

## M2 | 2026-12-18

JSBSim AT1 stabilized segment verified. Original GPL aircraft avoids conflicting C172 sale restrictions. 120 s exact local repeat, altitude error below 2 m, wind response and reset passed. See scripts/probe.py. See [test log](M2.log).

## M3 | 2026-12-18

Mounted IMU and barometer verified. Analytical gravity and rotation, lag, latency timestamps, dropout, deterministic JSBSim device integration. Config defaults normalized after a detected hash mismatch. See [test log](M3.log).

## M4 | 2026-12-18

Parquet recording and verification passed. Bounded row groups, manifests, private ideals and interrupted, missing and corrupt artifact tests. See [test log](M4.log).

## M5 | 2026-12-18

Generic event scheduler verified. Paired runs confirm causal wind response, isolated instrument and pressure offsets and unchanged physics for pure measurement events. See [test log](M5.log).

## M6 | 2026-12-18

AT1 panel verified and FlightGear pending. Verified 20 synchronized CPU frames, gauge movement and corruption handling. No FlightGear success claimed. Continue independent numerical and AT1-only gates. See [test log](M6.log).

## M7 | 2026-12-18

F1 proxies verified. Spectra, silence, clipping bounds, image endpoints, audio sample and clock checks. FlightGear and F3 calibration remain pending. See [test log](M7.log).

## M8 | 2026-12-18

Coded import tests passed with live exports pending. NTSB hosted CICTT TURB definitions verified. No approved real report export supplied. ASRS search maintenance. Fictional adapters excluded from evidence. See [test log](M8.log).

## M9 | 2026-12-18

Statistical and taxonomy compiler verified. Seeded stratification and nuisance variation, deduplication, rejection and public taxonomy provenance tests passed. See [test log](M9.log).

## M10 | 2026-12-18

Blind rule agent and constrained local adapter tested. 20 tests passed including observation isolation, execution delay and timeout fallback. llama.cpp b13435 CLI runs. Olmo acceptance followed later. See [test log](M10.log).

## M11 | 2026-12-18

Isolated batch and replay verified. 12 of 12 AT1 multimodal experiments completed with two workers. Exact physics and 29 logged actions on 30 s replay. Separate failure and quota tests passed. See [test log](M11.log).

## M12 | 2026-12-18

Loopback dashboard verified. Read-only viewer with configuration export. Separate evaluator request tested. Firefox screenshot in docs/dashboard.png. No job launch from browser. See [test log](M12.log).

## M13 | 2026-12-18

Held-out evaluation verified. Six training and six held-out runs. Three held-out events and three nominal. See benchmark.json for metrics with bootstrap intervals. Calibration on training nominal only. See [test log](M13.log).

## M14 | 2026-12-18

AT1 climb and descent profile passed. Controller-only demonstration. No takeoff, landing, empirical calibration or full flight. See [test log](M14.log).

## M15 | 2026-12-18

Offline development snapshot verified with open release gates. 31 tests passed on Windows in a second environment. Paired RGB and multimodal sample, evaluated batch and six learned proposals verified. At this checkpoint FlightGear, real report export and local Olmo acceptance were still open. See validation.md and acceptance.json. See [test log](M15.log).

### Additional acceptance evidence

- The CPU demo ran with the CPython offline audit hook inherited by workers. 12 statistical cases and 6 learned proposals completed. Each learned proposal replayed with exact aircraft fields and five recorded actions. The trained NumPy classifier is separate from Olmo. See [demo report](acceptance.json).
- The normal numerical run recorded 3,000 physical states and 4,800 device samples in 0.68 seconds of the recording loop. Peak working set at summary was 78,131,200 bytes. The four-second camera case recorded 20 complete AT1 PNG frames, 64,000 PCM samples and 3,200 vibration samples. Recording loop time was 1.74 seconds. These local timings exclude final verification and are not throughput promises.
- [Example](../examples/at1) verified from a fresh archive. A browser capture of the local UI is in [dashboard.png](dashboard.png).
- FlightGear 2024.1.8 is installed locally. The versioned transport XML, units and pose-rejection tests passed. Live imagery remains unaccepted. The published taxonomy file was checked independently of report export acceptance.
