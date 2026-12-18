# AeroTwin
AeroTwin records synchronized synthetic cockpit data from a fictional light aircraft driven by JSBSim. The verified CPU path covers stabilized flight, a climb and descent test, three generic anomaly models, numerical sensors, an original AT1 instrument-panel camera, modeled sound, vibration and relative light. The observer is a software policy. No hardware, people, live traffic or operational aircraft control.

**Development snapshot.** See [acceptance status](docs/implementation-status.md) for the separate FlightGear, real report, Olmo and full-flight gates. Olmo generated and replayed a bounded scenario and monitoring tasks on CPU. The included demo images come from the AT1 planar renderer. No real incident rates or calibrated sensor accuracy are claimed.

![AeroTwin local viewer with recorded panel and signals](docs/dashboard.png)

## Install

Use a source checkout with CPython 3.12.11 x64. Tested on Windows 11. At the root create a clean environment with `python -m venv .venv`. Activate it with `.\.venv\Scripts\Activate.ps1` in PowerShell or `source .venv/bin/activate` on a POSIX shell. The first installation needs access to PyPI or a prepared wheelhouse. The development and full CPU dependencies are pinned together.

```sh
python -m pip install -r requirements.lock
python -m pip install --no-build-isolation --no-deps -e .
aerotwin doctor
ruff check .
pytest -q
aerotwin verify-run examples/at1
aerotwin replay examples/at1
aerotwin dashboard --dataset examples/at1
```

Open http://127.0.0.1:8741 in a local browser. Select Play or scrub to 2 s and inspect the displayed altitude and monitoring response. Evaluator truth shows the private event interval. Ctrl+C stops the server. [The example](examples/at1) is an actual four-second recording with 20 PNG frames, 400 aircraft rows, mounted sensors, 16 kHz mono audio and task history.

## Automated demonstration

```sh
python scripts/demo.py --out outputs/my-demo
aerotwin dashboard --dataset outputs/my-demo/batch
```

The demo validates a test-only fixture, generates paired numerical and camera runs, remounts an IMU, compiles a public-taxonomy case, runs 12 statistical cases, evaluates held-out runs, trains the local inverse model and replays six learned proposals. It requires no cloud, GUI, FlightGear or language model. Choose a new directory for each invocation. See [acceptance output](docs/acceptance.json) and [reproduction notes](docs/validation.md).

## Individual experiments

```sh
aerotwin validate-config configs/smoke.yaml
aerotwin run --config configs/smoke.yaml --out outputs/check-fixture
aerotwin verify-run outputs/check-fixture
aerotwin run --config configs/normal.yaml --out outputs/level
aerotwin run --config configs/abnormal.yaml --out outputs/discrepancy
aerotwin run --config configs/multimodal.yaml --out outputs/panel-normal
aerotwin run --config configs/camera.yaml --out outputs/panel-event
aerotwin replay outputs/panel-event
aerotwin scenarios generate --config configs/batch.yaml --count 3 --generator public --out outputs/taxonomy-plans
aerotwin batch --config configs/batch.yaml --runs 12 --workers 2 --out outputs/study
aerotwin evaluate --dataset outputs/study --out outputs/study/benchmark
aerotwin batch --config configs/batch.yaml --training outputs/study --generator learned --runs 6 --workers 2 --out outputs/learned-study
```

Use a generated plan JSON as the --config argument to run. The public generator defaults to a broad CICTT taxonomy definition. A reviewed report export is optional. Statistical generation uses seeded stratified coverage. Learned generation trains from verified response traces using NumPy. The optional local language adapter has separate prerequisites. The batch summary lists failed and completed jobs, and the CLI exits unsuccessfully on any failed job.

## Configuration and evidence

| File or guide | Purpose |
|---|---|
| [Blueprint](docs/blueprint.md) and [milestones](docs/implementation-status.md) | Requirements and verification record |
| [Architecture](docs/architecture.md) and [schemas](docs/schemas) | Simulation order, trust boundary, v1 fields |
| [AT1](docs/model-cards.md) and [frames](docs/frames-and-units.md) | Physics assumptions, controls, units and limits |
| [Sensor setup](configs/sensors.yaml) and [forward models](docs/sensor-models.md) | Positions, rotations, rates, latency, dropout, gain and noise |
| [Camera](docs/visuals.md) and [profile](configs/profile.yaml) | Verified software panel and optional phase test |
| [Scenario models and imports](docs/scenario-models.md) | Supported adapters, sources, distributions and calibration boundaries |
| [Local models](models/README.md) | Trained coverage agent, optional Olmo weights and CPU runtime |
| [Dataset card](docs/dataset-card.md) | Stream dictionary, split rules, metrics and intended uses |
| [Notices](THIRD_PARTY_NOTICES.md), [inventory](licenses/packages.json) and [license](LICENSE) | Component provenance and GPL-3.0-or-later terms |

Only smoke.yaml uses F0. Changing mount position or noise changes the device output. The JSBSim controller does not consume corrupted experimental sensors. F1 signals use explicit uncalibrated assumptions. The profile test does not include takeoff or landing.
